# Phân biệt truy vấn, biểu thức và phép biến đổi dữ liệu

Một panel Grafana có thể hiển thị tỷ lệ HTTP 5xx, độ trễ p95, số log lỗi hoặc bảng tổng hợp nhiều dịch vụ. Tuy nhiên, **cùng một con số trên panel có thể được tạo ra bằng ba cơ chế khác nhau**: tính ngay trong truy vấn gửi tới nguồn dữ liệu, kết hợp kết quả bằng **Grafana expressions**, hoặc xử lý kết quả bằng **transformations** của panel. Ba cơ chế có vị trí thực thi, phạm vi áp dụng, cách xử lý dữ liệu thiếu và khả năng tái sử dụng khác nhau.

Đây là bài thuộc chương **Truy vấn panel** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để điều tra sự cố hệ thống. Hiểu rõ ba lớp xử lý giúp người học viết truy vấn đáng tin cậy, thiết kế panel dễ bảo trì và tránh giả định rằng mọi phép tính xuất hiện trên dashboard đều có thể dùng làm alert.

Sau bài học, bạn có thể:

- Chỉ ra sự khác nhau giữa **data source query**, **Grafana server-side expression** và **panel transformation**.
- Chọn đúng lớp xử lý cho lọc dữ liệu, tính toán theo nhãn, kết hợp chuỗi, dựng bảng và định dạng kết quả.
- Tạo một tỷ lệ lỗi từ Prometheus bằng truy vấn gốc hoặc bằng Math expression và giải thích những điều kiện để hai kết quả tương đương.
- Dùng transformations để tổ chức dữ liệu cho Table và Time series mà không làm sai ngữ nghĩa dữ liệu gốc.
- Chẩn đoán kết quả trống, nhãn lệch, timestamp lệch, phép chia không xác định và sai khác giữa panel với alerting.

## 1. Ba lớp xử lý cùng tham gia tạo một panel

Khi người dùng tải dashboard, Grafana xử lý cấu hình panel, thực hiện các data source queries và trả kết quả về dạng dữ liệu phù hợp với Grafana. Nếu panel sử dụng Grafana expressions, phần xử lý biểu thức diễn ra ở phía dịch vụ Grafana theo hỗ trợ của bản triển khai. Sau đó, các **panel transformations** được áp dụng để chuẩn bị dữ liệu cho phần hiển thị. Khái niệm này khác với việc một hàm PromQL cũng được gọi là “expression” trong chính ngôn ngữ truy vấn.

```mermaid
flowchart LR
    U["Variables + time range + panel query"] --> A["A/B: truy vấn tại data source"]
    A --> S["Prometheus / Loki / Tempo hoặc nguồn khác"]
    S --> R["Kết quả: time series, table, logs, traces"]
    R --> E["C/D: Grafana expressions (nếu dùng)"]
    E --> T["Panel transformations (nếu dùng)"]
    T --> V["Field options + visualization"]
    R --> T
    R --> V
    E -. "Có thể tham gia đánh giá alert được hỗ trợ" .-> AL["Grafana-managed alerting"]
```

Sơ đồ mô tả luồng logic, không hàm ý mọi plugin và mọi loại kết quả đều hỗ trợ tất cả các nhánh. Truy vấn traces hoặc raw log lines có thể cần cách trình bày chuyên biệt và không tự động phù hợp để tính Math expression.

| Lớp | Đầu vào | Nơi xử lý chính | Thường dùng để | Giới hạn quan trọng |
| --- | --- | --- | --- | --- |
| **Truy vấn nguồn (query)** | PromQL, LogQL, TraceQL, SQL hoặc query builder của plugin | Data source/backend tương ứng; Grafana chuyển tiếp/điều phối | Chọn, lọc, tổng hợp và tính chỉ số gần dữ liệu | Bị giới hạn bởi ngôn ngữ, phiên bản, dữ liệu và quyền của nguồn |
| **Grafana expressions** | Kết quả số/time series từ các query hoặc expression khác, qua Ref ID | Hệ xử lý expression ở phía Grafana đối với các luồng được hỗ trợ | Reduce, Math, Resample, Threshold; kết hợp kết quả số | Ghép nhãn/thời gian, kiểu dữ liệu, hỗ trợ plugin và alert evaluation |
| **Panel transformations** | Data frames đã truy vấn về panel | Lớp xử lý dữ liệu của panel, phục vụ hiển thị | Join bảng, đổi tên/sắp xếp trường, tính cột, đổi kiểu, lọc hàng | Không tự thay truy vấn nguồn hoặc phép tính alert phía server |

**Ghi nhớ từ đầu:** định dạng màu, đơn vị %, decimal places, thresholds để tô màu hay legend thường thuộc **field options/visualization**, không phải lúc nào cũng là phép tính dữ liệu. Một Stat được định dạng “Percent (0.0–1.0)” chỉ thay cách đọc số 0,05 thành 5%; nó không tự chia numerator cho denominator.

## 2. Truy vấn nguồn dữ liệu: tính gần nơi dữ liệu được lưu

Một **data source query** được định nghĩa ở phần **Queries** của panel hoặc trong Explore. Grafana dùng plugin để chuyển truy vấn sang API/backend tương ứng. Phần lớn công việc như lọc, gom nhóm, chọn khoảng thời gian và tổng hợp nên được thực hiện tại nguồn nếu ngôn ngữ hỗ trợ và kết quả có ngữ nghĩa rõ ràng.

### 2.1. Prometheus: PromQL xử lý metrics

Giả sử Prometheus có counter minh họa `http_requests_total` với các labels `service`, `environment`, `status`, `route`. Tên metric và nhãn này **không phải mặc định bắt buộc**; cần đối chiếu instrumentation thực tế.

Query A — tốc độ request mỗi giây, gom theo dịch vụ:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Query B — tốc độ request lỗi HTTP 5xx:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
```

Hai query trả **time series số** có label `service`, thuận lợi cho việc đối chiếu hoặc tính tỷ lệ ở các lớp tiếp theo. `rate()` tính tốc độ tăng counter theo giây trong cửa sổ; kết quả phụ thuộc dữ liệu có đủ sample, định nghĩa nhãn và tần suất scrape.

Nếu chỉ cần tỷ lệ lỗi ngay tại Prometheus, tính cả tử và mẫu trong **một** query:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Đây vẫn là **một truy vấn PromQL**, dù bên trong có dấu chia và nhiều toán tử. Không gọi dấu `/` trong đoạn PromQL là “Grafana Math expression”; phép chia được **Prometheus** đánh giá, với quy tắc matching nhãn của PromQL. Giá trị 0,05 là tỷ lệ 5%; đặt unit panel **Percent (0.0–1.0)**.

Nếu mẫu số bằng 0 hoặc thiếu series, tỷ lệ có thể không xác định, không hữu hạn hoặc rỗng tùy dữ liệu/phép toán. **Không tự điền 0%** để che việc không có request hay mất telemetry.

### 2.2. Loki: LogQL cho logs và metric từ logs

Ví dụ query dòng log:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

Query này trả **log lines** phù hợp, thường nên xem trong Logs visualization hoặc Explore. Nếu muốn dựng biểu đồ số log chứa chuỗi `timeout` trong cửa sổ năm phút, cần một **LogQL metric query**:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Sự khác nhau không nằm ở tên panel: query thứ nhất trả các sự kiện, query thứ hai trả giá trị số theo thời gian. Chúng có mục tiêu khác nhau; số lần xuất hiện chữ `timeout` không tự tương đương số HTTP request thất bại.

### 2.3. Tempo: TraceQL và truy xuất trace

Khi nguồn Tempo/phiên bản đang dùng hỗ trợ TraceQL, một truy vấn minh họa là:

```traceql
{ resource.service.name = "checkout" }
```

Kết quả dùng để tìm traces/spans mang thuộc tính tương ứng. Trace search, trace view và các khả năng tính metrics từ traces phụ thuộc backend, phiên bản và cấu hình. Không giả định một bộ traces trả về từ Tempo có thể đưa thẳng vào Math expression để chia thành tỷ lệ lỗi: traces có thể bị sampling, dữ liệu không phải chuỗi số tương thích, và mẫu số không đại diện mọi request.

### 2.4. Khi nào nên ưu tiên query tại nguồn?

Ưu tiên làm ở nguồn khi cần **lọc sớm**, gom nhãn, aggregate dữ liệu lớn, tính toán nghiệp vụ cần định nghĩa rõ hoặc dùng cùng kết quả cho nhiều nơi. Ví dụ: tính `rate`, `histogram_quantile` và tỷ lệ lỗi trong PromQL; parse/filter logs trong LogQL; tìm spans theo thuộc tính qua TraceQL.

Một query gọn ở nguồn giúp giảm số series gửi tới Grafana và tránh phải join hàng nghìn hàng trong panel. Tuy nhiên, không phải backend nào cũng hỗ trợ mọi phép kết hợp, nhất là giữa **hai data sources khác loại**.

## 3. Grafana expressions: xử lý kết quả theo Ref ID

Trong giao diện query của các phiên bản Grafana hỗ trợ, một panel có thể chứa query **A**, query **B**, sau đó thêm một **Expression** mang Ref ID **C**. Expression lấy kết quả của A/B làm đầu vào, không thay thế ngôn ngữ query riêng của Prometheus/Loki/Tempo.

Các thao tác Grafana expressions thường gặp:

| Expression | Công dụng | Ví dụ | Cần chú ý |
| --- | --- | --- | --- |
| **Math** | Tính toán số và chuỗi kết quả | `$B / $A` | Ghép nhãn, timestamp, mẫu số, kiểu dữ liệu |
| **Reduce** | Rút từng series thành một số | Last, Mean, Min, Max, Total | Trị cuối có thể cũ; mất diễn biến thời gian |
| **Resample** | Đưa các series về các timestamp/nhịp lấy mẫu tương thích | Lấy mẫu mỗi 1 phút | Cách upsample/downsample ảnh hưởng ý nghĩa dữ liệu |
| **Threshold** | Tạo kết quả cho điều kiện ngưỡng, khi tính năng có sẵn | So với ngưỡng định trước | Không đồng nghĩa cấu hình màu thresholds trên panel |

Một số khả năng, tên thao tác và vị trí nút thay đổi theo phiên bản/edition. Hãy kiểm tra trên instance thực hành thay vì suy từ hình minh họa của một bản Grafana khác.

### 3.1. Ví dụ tính error rate bằng Math

Giả sử giữ nguyên A và B ở mục trước:

- **A**: tổng request/s, một series có label `service="checkout"`.
- **B**: request 5xx/s, cùng label `service="checkout"`.
- **C**: Grafana Math expression, công thức `$B / $A`.

Khi A = 100 request/s và B = 4 request lỗi/s tại cùng thời điểm, C = 0,04, tương đương 4%. Đặt format **Percent (0.0–1.0)** trên C.

**Tại sao dùng Ref ID?** Các biến `$A` và `$B` trong Grafana Math không phải dashboard variables `$service` hay `$environment`. Chúng tham chiếu **đầu ra** của query/expression khác trong chính panel hoặc ngữ cảnh được hỗ trợ. Đổi tên query hoặc Ref ID mà không sửa expression có thể làm biểu thức lỗi.

**Điều kiện để kết quả đúng:** A/B phải có dạng số phù hợp, biểu diễn cùng phạm vi request, cùng nhóm labels và các điểm thời gian được căn chỉnh. Nếu A tính toàn dịch vụ nhưng B tính riêng một route, phép chia có thể có ý nghĩa sai hoặc không tạo kết quả như mong đợi.

### 3.2. Ghép series theo nhãn không phải ghép hàng tùy ý

Khi có nhiều series, Grafana Math dùng quy tắc ghép kết quả theo labels. Điều này không hoàn toàn giống phép kết hợp vector của PromQL. Vì vậy cần giữ **bộ nhãn rõ ràng, đối xứng giữa các query**, đặc biệt với `service`, `route`, `region` hoặc `environment`.

Giả sử:

| Query | Nhãn series | Giá trị |
| --- | --- | ---: |
| A: tổng requests | `{service="checkout", region="east"}` | 100 |
| A: tổng requests | `{service="checkout", region="west"}` | 200 |
| B: requests lỗi | `{service="checkout"}` | 12 |

Không thể tùy tiện lấy 12 chia cho từng region rồi coi là error rate vùng đó. Tử số không được chia theo cùng chiều với mẫu số. Một expression có thể ghép series ngoài dự kiến hoặc không cho ra kết quả hợp lệ, tùy labels và luật kết hợp.

Giải pháp tốt nhất thường là sửa A và B tại nguồn để cùng `sum by (service, region)`, hoặc cùng `sum by (service)`, theo câu hỏi mong muốn. Nếu hai nguồn khác loại có nhãn khác nhau, cần xác định quy tắc ánh xạ trước khi thực hiện Math.

### 3.3. Timestamp, resampling và Null

A và B có thể đến từ hai data sources với tần suất, offset hoặc độ trễ khác nhau. Khi chia hai **time series**, các timestamp phải đủ tương thích để có phép toán theo thời điểm. Nếu không, kết quả có thể rỗng, thiếu điểm hoặc sai nghĩa khi được ghép không đúng.

**Resample** trong Grafana expressions có thể giúp căn chỉnh nhịp lấy mẫu trong những trường hợp được hỗ trợ, nhưng chọn cách lấy mẫu cũng là một quyết định dữ liệu:

- Dùng giá trị trước có thể tạo cảm giác đo liên tục dù nguồn không phát sample mới.
- Nội suy tuyến tính có thể phù hợp với một vài đại lượng liên tục, nhưng không phù hợp với mọi loại sự kiện/counter.
- Gom nhiều điểm thành một có thể làm mờ những đỉnh sự cố ngắn.

Không áp dụng resample chỉ vì “đồ thị trông đẹp hơn”. Trước hết xác minh time range, step, nhịp thu thập và ý nghĩa đại lượng.

### 3.4. Reduce không giống phép tổng hợp của nguồn

Nếu C là error rate theo thời gian, có thể thêm **Reduce** để lấy giá trị `Last`/`Mean`/`Max` theo định nghĩa mong muốn. Kết quả là số đại diện cho series, phù hợp với một số Stat hoặc bước đánh giá ngưỡng.

Nhưng Reduce **Mean của các tỷ lệ theo thời điểm** không tự bằng tỷ lệ tổng lỗi/tổng request toàn cửa sổ khi traffic dao động. Ví dụ, một phút có 1/1 request lỗi và một phút có 0/99 request lỗi:

| Cửa sổ | Số lỗi | Tổng request | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Phút 1 | 1 | 1 | 100% |
| Phút 2 | 0 | 99 | 0% |
| Trung bình hai tỷ lệ | — | — | **50%** |
| Tỷ lệ toàn cửa sổ | **1** | **100** | **1%** |

Muốn SLI tỷ lệ lỗi **toàn cửa sổ**, tính từ tổng tử và mẫu ở nguồn với phương pháp/loại metric phù hợp. Đừng lấy trung bình giản đơn các tỷ lệ đã tính theo bucket hoặc service mà không xét trọng số.

### 3.5. Khi nào nên dùng Grafana expressions?

Dùng khi cần tổ hợp vài kết quả số hoặc time series đã được truy vấn từ các nguồn (theo khả năng plugin), khi muốn một phép tính rõ ràng bằng Ref IDs, hoặc khi thiết kế bước đánh giá số trong Grafana-managed alerting. Đối với phép tính đơn giản thuộc cùng Prometheus và cùng tập nhãn, PromQL thường dễ kiểm chứng và hiệu quả hơn.

Nếu expression không chạy dù A/B đều có dữ liệu, hãy kiểm tra **loại dữ liệu, labels, timestamps, error của expression** thay vì chỉ xem thông báo “query success” của A/B.

## 4. Panel transformations: sắp xếp và tính trên dữ liệu đưa về panel

Transformations hoạt động trên **data frames** mà Grafana đã nhận về để chuẩn bị cho visualization. Chúng có thể thay đổi tên/cấu trúc trường, ghép bảng, lọc hàng, đổi kiểu, tính thêm trường hoặc reduce dữ liệu. Thứ tự transforms rất quan trọng: **đầu ra của transformation trước là đầu vào cho transformation sau**.

### 4.1. Nhận diện transformations phổ biến

| Transformation | Tác dụng thường dùng | Trường hợp áp dụng |
| --- | --- | --- |
| **Organize fields by name** | Ẩn, đổi tên, sắp xếp trường trong frame phù hợp | Bảng kết quả gọn, tiêu đề dễ hiểu |
| **Filter fields by name** | Chọn các trường cần hiển thị | Loại các cột không cần trong bảng |
| **Labels to fields** | Đưa labels của series thành trường/bảng | Bảng theo `service` hoặc `route` |
| **Join by field** | Kết hợp data frames dựa vào trường chung | Ghép traffic và lỗi theo `route` |
| **Add field from calculation** | Tạo cột tính toán mới | Tính `errors / requests` trong một bảng |
| **Convert field type** | Chuyển kiểu số/chuỗi/thời gian theo khả năng | Chuyển cột dạng chuỗi về số trước phép tính |
| **Group by** | Gom hàng và áp dụng phép tính theo nhóm | Bảng tổng hợp theo vùng |
| **Reduce** | Rút các series/fields về thống kê | Làm gọn số liệu cho Table/Stat |

Tên và khả năng của từng transformation có thể khác tùy phiên bản và kiểu frame đầu vào. Một transformation chỉ có ích khi **dữ liệu đã về đúng hình dạng mà nó xử lý được**.

### 4.2. Ví dụ dựng bảng theo route

Giả sử hệ thống có hai bảng kết quả được truy vấn thành công tại nguồn:

**Query A — lưu lượng theo route**

| route | requests_per_sec |
| --- | ---: |
| `GET /items` | 200 |
| `POST /orders` | 80 |

**Query B — request lỗi theo route**

| route | errors_per_sec |
| --- | ---: |
| `GET /items` | 2 |
| `POST /orders` | 8 |

Trong một Table panel, có thể dùng:

1. **Join by field** theo trường `route` để đưa hai giá trị vào cùng hàng.
2. **Add field from calculation** để tạo `error_rate = errors_per_sec / requests_per_sec`.
3. **Organize fields by name** để đặt tên cột rõ ràng, sắp thứ tự `route`, `requests_per_sec`, `errors_per_sec`, `error_rate`.
4. **Field options** để định dạng `error_rate` theo % và đặt ngưỡng màu có ý nghĩa với SLO.

Kết quả:

| route | requests/s | errors/s | error rate |
| --- | ---: | ---: | ---: |
| `GET /items` | 200 | 2 | 1% |
| `POST /orders` | 80 | 8 | 10% |

Đây là ví dụ dữ liệu **đã được tổng hợp để minh họa**. Trong thực tế, Prometheus time series cần được chuyển về frame/bảng có giá trị tương ứng với cùng thời điểm hoặc cửa sổ, ví dụ bằng **instant query** hay một bước Reduce có định nghĩa rõ. Nếu mỗi query chứa nhiều điểm thời gian, không được join tùy ý mà không xét timestamp.

### 4.3. Cẩn thận với inner/outer join và missing rows

Giả sử B chỉ có `POST /orders` vì nguồn chỉ xuất metric lỗi cho route có lỗi. Nếu join kiểu inner, hàng `GET /items` có thể biến mất khỏi bảng; nếu outer join, hàng đó có thể được giữ nhưng ô `errors_per_sec` sẽ trống.

**Ô trống không luôn là 0.** Nó có thể nghĩa là nguồn không phát metric cho trường hợp 0 lỗi, query lọc sai, hoặc thiếu ingest. Chỉ thay null bằng 0 nếu có quy ước rõ ràng rằng **không có series lỗi** với một route đang có traffic tương đương **0 sự kiện lỗi** và đường quan sát được xác minh đầy đủ.

Với hai nguồn có cùng tên trường nhưng giá trị không đồng nghĩa (ví dụ `route` chuẩn hóa khác nhau), transformation Join by field sẽ không tự giải quyết vấn đề mô hình dữ liệu. Cần thống nhất khóa trước.

### 4.4. Calculations trong transformation không phải Grafana Math

Đều có thể tạo cột A/B, nhưng hai phép tính khác về đầu vào và vị trí:

- **Grafana Math expression** dùng **Ref ID `$A`/`$B`** và các number/time series; có thể tham gia luồng tính toán phía server khi được hỗ trợ.
- **Add field from calculation** dùng **các trường hoặc hàng** của data frame đã tới panel; mục tiêu chính là tạo đầu vào phù hợp cho visualization.

Ví dụ, tính `errors_per_sec / requests_per_sec` sau khi join bảng là **panel transformation**; cùng hai series được xử lý bằng công thức `$B / $A` trong vùng **Expressions** là **Grafana Math expression**. Tên bước, nơi chạy và quy tắc ghép dữ liệu là bằng chứng phân biệt.

### 4.5. Transformations không thay thế quyền truy vấn

Một transformation lọc bỏ `environment="prod"` khỏi bảng chỉ ẩn dữ liệu **sau khi đã được truy vấn**; nó không phải kiểm soát truy cập backend. Nếu cần giới hạn dữ liệu theo tenant, cluster, vùng hoặc phân quyền, phải thực hiện ở data source/query và lớp kiểm soát truy cập được hỗ trợ. Ẩn một cột bằng transformation cũng không làm bí mật dữ liệu đã tải vào trình duyệt.

## 5. Chọn đúng lớp xử lý theo mục tiêu

| Tác vụ | Nơi ưu tiên | Vì sao | Có thể dùng nơi khác? |
| --- | --- | --- | --- |
| Lọc `environment`, `service` trước khi lấy metrics | Query tại Prometheus | Giảm dữ liệu phải gửi, giữ phạm vi nguồn | Variables hỗ trợ dựng điều kiện, không tự thay filter nguồn |
| Tính tốc độ counter `rate()` | PromQL | Hiểu counter reset và sample windows | Không nên trừ hai điểm thô tùy tiện trong panel |
| Tính p95 từ histogram buckets | PromQL thích hợp với loại histogram | Tổng hợp bucket đúng ngữ nghĩa | Không lấy trung bình các p95 từ Stat |
| Tính error rate từ cùng Prometheus | PromQL | Phép chia và matching nhãn rõ ràng, dễ tái dùng | Grafana Math nếu đầu ra A/B tương thích |
| Kết hợp một vài time series số từ hai nguồn | Grafana expressions khi được hỗ trợ | Biểu thức theo Ref IDs | Cần đảm bảo loại dữ liệu, labels và timestamps |
| Đặt tên, ẩn, sắp thứ tự cột Table | Transformations/field options | Thuộc nhu cầu trình bày | Query có thể alias tên trường nhưng không luôn tiện |
| Join bảng nhỏ theo khóa chung để hiển thị | Transformations | Chuẩn bị bảng từ các frames | Làm tại backend nếu một nguồn hỗ trợ join hiệu quả |
| Chuyển raw logs sang số đếm theo thời gian | LogQL metric query | Tính ở backend trên logs | Không tính từ vài log lines đã bị limit rồi suy ra tổng |
| Đánh giá alert theo điều kiện số | Query + expressions hỗ trợ trong alerting | Cần chạy ở phía server khi rule được đánh giá | Panel transformations không phải nguồn đánh giá alert |
| Đặt đơn vị %, nhãn legend, màu cảnh báo | Field options/visualization | Giúp người xem đọc, không thay ngữ nghĩa phép đo | Có thể đặt alias/query label song song |

**Nguyên tắc chọn:** tính toán ảnh hưởng đến **định nghĩa chỉ số** nên được kiểm soát ở nguồn hoặc expression có thể kiểm chứng; transformations phù hợp nhất để **tổ chức kết quả và hỗ trợ đọc panel**. Ngoại lệ phụ thuộc yêu cầu thật của dữ liệu, hiệu năng và năng lực plugin.

## 6. Một chỉ số, ba cách tạo: so sánh được khi nào?

Xét chỉ số **HTTP 5xx error rate** cho `checkout`. Có ba cách:

**Cách 1 — Một query PromQL:** tính tổng `rate(http_requests_total{status=~"5.."})` chia tổng `rate(http_requests_total)` ngay trong Prometheus. Backend trả một series tỷ lệ.

**Cách 2 — Hai queries và Grafana Math:** A trả traffic/s; B trả lỗi/s; C có `$B / $A`. Đây là phép tính theo đầu ra hai query. Với cùng phạm vi, nhãn và thời gian, C có thể tương đương cách 1.

**Cách 3 — Hai bảng và transformation:** A/B mỗi query lấy giá trị phù hợp của route/cửa sổ, Join by field theo `route`, Add field from calculation tạo tỷ lệ. Đây là phép tính để trình bày bảng.

Kết quả số có thể giống nhau trong tình huống đơn giản nhưng **không mặc định tương đương**:

- Nếu A đo tất cả region còn B chỉ đo `region="east"`, tỷ lệ không cùng mẫu.
- Nếu A và B dùng các cửa sổ `rate` hoặc nhịp lấy mẫu khác nhau, phép chia không cùng thời điểm.
- Nếu một query trả series thiếu nhãn, phép ghép trong Math/Join có thể khác PromQL.
- Nếu transformation dùng `Last` từ những series có mẫu cuối ở hai thời điểm khác nhau, tỷ lệ bảng có thể trộn giá trị không đồng thời.
- Nếu chỉ nhìn 100 dòng log đầu tiên rồi dùng transformation `Count`, kết quả không phản ánh số log thực sự trong backend.
- Nếu mẫu số là 0 hoặc bị mất, không được mặc định tỷ lệ là 0%.

### Ví dụ chênh lệch do Reduce

Trong hai phút, traffic lần lượt là 100 và 1 request, còn request lỗi lần lượt là 0 và 1. Tỷ lệ theo phút tương ứng 0% và 100%. Lấy **Mean của hai tỷ lệ** cho ra 50%, trong khi **tỷ lệ toàn cửa sổ** chỉ là 1/101, xấp xỉ 0,99%. Cùng dữ liệu gốc nhưng câu hỏi khác và thứ tự tính toán khác tạo kết quả khác.

Trước khi chọn lớp xử lý, hãy viết công thức bằng lời: **“Số request lỗi trong cùng tập request và cùng cửa sổ / tổng request của tập đó”**. Công thức định nghĩa tập dữ liệu và mẫu số, còn Grafana chỉ giúp thực hiện và hiển thị.

## 7. Ref ID, variables, thời gian và data frames

### 7.1. Ref ID không phải variable

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| Query Ref ID | A, B, C | Định danh kết quả truy vấn/expression trong panel |
| Dashboard variable | `$service`, `$environment` | Người dùng chọn phạm vi truy vấn |
| Grafana built-in interval | `$__rate_interval`, `$__interval` | Khoảng tính phù hợp query/độ phân giải, tùy nguồn |
| Label từ backend | `service="checkout"` | Thuộc tính dữ liệu để lọc/nhóm/matching |
| Field name của data frame | `errors_per_sec` | Khóa mà transformation/visualization thao tác |

Ví dụ selector PromQL trong dashboard có variables:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

${service:regex} là giá trị dashboard variable được Grafana nội suy thành regex; `$A` trong Math là Ref ID, không phải cùng cơ chế. Phải kiểm tra kết quả nội suy khi bật lựa chọn multi-value hoặc All, đặc biệt trong regex matcher `=~`.

### 7.2. Instant, range và ý nghĩa phép tính

Một query **range** trả nhiều mốc thời gian, phù hợp với Time series. Query **instant** trả kết quả tại một thời điểm đánh giá, phù hợp hơn cho một số Stat hoặc bảng tổng hợp hiện tại. Cùng PromQL có thể cho kết quả khác khi dùng instant/range vì cách xét thời gian.

Ví dụ `sum(rate(...[5m]))` trên time range dài cho nhiều điểm tỷ lệ mỗi điểm dùng cửa sổ 5 phút, trong khi instant query cho một giá trị ở thời điểm đánh giá. Một transformation `Reduce → Last` trên range không nhất thiết cho cùng kết quả với instant query nếu timestamp cuối, step hoặc trạng thái sample khác nhau.

Luôn ghi rõ:

- **Time picker** của dashboard và panel time override, nếu có.
- **Step/interval/min interval** và cửa sổ `rate` để tránh thiếu sample hoặc làm mờ sự cố.
- **Đơn vị đo** (request/s, request, giây, millisecond, phần trăm).
- **Ngữ nghĩa của null/No data** và tính mới của sample.

### 7.3. Frame và thứ tự transforms

Kết quả data source thường được Grafana chuẩn hóa thành các **data frames** chứa fields và values. Một Time series có thể có trường Time, Value và metadata nhãn; một Table có các cột theo khóa/hàng. Transformation như `Join by field` cần các field chung có ngữ nghĩa tương ứng.

Ví dụ thứ tự thường hợp lý khi dựng bảng: **Labels to fields → Join by field → Add field from calculation → Organize fields**. Nếu `Organize fields` ẩn trường khóa `route` trước khi join, bước join có thể thất bại hoặc ghép sai. Nếu Convert field type diễn ra sau phép chia thay vì trước, có thể nhận giá trị không hợp lệ khi một cột vốn là chuỗi.

Hãy xem **Inspect → Data** trước và sau transformations (theo khả năng giao diện/phiên bản) để biết cấu trúc thực của frame. Đừng sửa mù theo hình dáng cuối cùng của panel.

## 8. Alerting: tại sao transformation trên panel chưa đủ?

Trong **Grafana-managed alerting**, rules cần được đánh giá độc lập phía server vào lịch định kỳ; chúng không phụ thuộc việc ai đó đang mở dashboard. Một query có kết quả số và các **Grafana expressions** được cơ chế alerting hỗ trợ có thể tham gia quy trình đánh giá. **Panel transformations** phục vụ hiển thị panel, vì vậy không mặc định được thực thi như bước tính trong rule.

### Ví dụ sai giả định

Bạn có panel Table:

1. Query A trả tổng requests.
2. Query B trả requests lỗi.
3. Panel transformation Join + Add field tính tỷ lệ lỗi.
4. Cột ratio được tô đỏ khi trên 5%.

Màu đỏ trên bảng **không tạo ra alert rule** và phép tính ratio trong transformation **không tự trở thành alert query**. Khi cần cảnh báo, phải đưa công thức vào một query hợp lệ hoặc chuỗi expression phù hợp với cơ chế Grafana-managed alerting.

### Ví dụ hướng triển khai alert được hỗ trợ

Tại Grafana-managed alert rule trong lab:

- Query A: trả tỷ lệ 5xx dưới dạng series số, chẳng hạn một PromQL tính ratio tại nguồn.
- Expression B: dùng Reduce phù hợp để nhận giá trị đánh giá nếu query/alert workflow yêu cầu.
- Expression C hoặc condition: so sánh tỷ lệ với ngưỡng 0,05 bằng khả năng Math/Threshold/condition theo phiên bản.
- Quy định hành vi **No Data** và **Error**, thời gian pending và các nhãn nhóm alert.

Nếu dữ liệu chỉ có ở logs, thông thường cần LogQL **metric query** trả số, không dùng nguyên raw log lines để làm biểu thức điều kiện. Nếu data source plugin không hỗ trợ luồng đánh giá phía server, query dù chạy trên panel vẫn có thể không được dùng trực tiếp trong Grafana-managed alerts.

Lưu ý: data source-managed alerting, điều kiện evaluation và tính năng tùy edition/phiên bản có thể khác; luôn kiểm tra rule bằng **Preview/evaluation** trong lab. Không suy luận thành công từ việc panel đổi màu.

## 9. Hiệu năng và khả năng bảo trì: làm ít việc nhất ở lớp cần thiết

Trong dashboard nhiều panel, nơi đặt phép tính ảnh hưởng trực tiếp tới tốc độ truy vấn và khả năng điều tra.

**Tối ưu tại nguồn:** lọc sớm theo `service`/`environment`, hạn chế series cardinality cao, tổng hợp trước khi truyền. Ví dụ, một query `sum by (route)` có thể trả vài chục series thay vì hàng nghìn series theo pod/instance, tùy mục tiêu.

**Giảm số queries và expressions không cần thiết:** khi Prometheus có thể tính tỷ lệ bằng một query rõ nghĩa, không nhất thiết tách hàng loạt query rồi ghép ở Grafana. Tuy nhiên, tách A và B có thể hữu ích khi cần đồng thời hiển thị numerator, denominator và ratio để chẩn đoán.

**Tránh join dữ liệu quá lớn trong panel:** transformations chạy trên dữ liệu đã được trả về, nên nhiều series/hàng có thể tốn băng thông và tài nguyên trình duyệt. Nếu backend hỗ trợ join/aggregate hiệu quả, cân nhắc đẩy xử lý đó về nguồn.

**Tái sử dụng định nghĩa SLI:** định nghĩa error rate hoặc latency quan trọng cần thống nhất giữa dashboard, alerting và báo cáo. Có thể dùng một truy vấn được chuẩn hóa, recording rules hoặc cơ chế chia sẻ phù hợp với backend để giảm nguy cơ một panel tính khác alert.

**Provisioning:** lưu dashboard/alert rule và data source UIDs theo quy trình quản lý phiên bản. Khi sửa query Ref IDs, tên variable, trường transformation hoặc data source UID, kiểm tra lại panel, link và alert liên quan; JSON dashboard có thể thay đổi theo phiên bản.

## 10. Chẩn đoán lỗi theo lớp xử lý

Khi panel hiển thị số bất thường, hãy kiểm tra từng lớp, từ query gốc tới transformation:

| Triệu chứng | Lớp cần xem trước | Kiểm tra cụ thể |
| --- | --- | --- |
| Query trả rỗng trong Explore | Nguồn dữ liệu/query | Labels, time range, nguồn, quyền, retention, cú pháp |
| Query thành công nhưng expression C lỗi | Expressions | Ref IDs A/B, kiểu number/series, labels, timestamp, mẫu số |
| C trả kết quả nhưng panel Table thiếu hàng | Transformations | Join kiểu inner/outer, field khóa, filter/reduce, thứ tự transforms |
| Tỷ lệ sai khi thay region/route | Query/Math | Tử/mẫu khác phạm vi, khác `by(...)` hoặc nhãn bị ghép sai |
| Có giá trị cũ dù nguồn ngừng cập nhật | Query/reduce/visualization | Time range, Last not null, stale series, nối null |
| Unit % hiển thị 500 thay vì 5 | Field options/công thức | Số gốc 5 hay 0,05; Percent (0–100) hay (0–1) |
| Biểu đồ có dữ liệu nhưng alert báo No Data | Alert query/evaluation | Server-side support, rule timeframe, expressions, quyền |
| Query nhiều route làm dashboard chậm | Query và payload | Lọc/gom tại nguồn, giảm cardinality, step, dữ liệu trả về |
| Transformation tính tỷ lệ thành null | Transformations | Field số/chuỗi, null, mẫu số 0, khóa join, phép tính |

### Checklist chẩn đoán tại Grafana

1. **Mở Explore** với query tương đương để xem kết quả gốc trên đúng data source.
2. **Xem Query Inspector/Inspect Data** trong panel, nhận diện Ref IDs, request, response và frames theo khả năng phiên bản.
3. **Tạm phân tích từng bước**: kiểm tra A, B; sau đó C/D expressions; cuối cùng từng transformation.
4. **Đối chiếu phạm vi**: service, environment, region, route, time range và đơn vị.
5. **Thử trường hợp biên**: không có traffic, thiếu metric, một route chỉ có lỗi, labels không khớp, timestamps lệch.
6. **Xác minh nơi đánh giá**: nếu dùng alerting, kiểm tra trong rule evaluation chứ không chỉ trong panel.

Không phải mọi lỗi đều là bug của plugin. Một query hợp lệ có thể trả rỗng vì không có sample; một expression hợp lệ có thể cho kết quả không mong muốn do khác labels; một transformation đúng cú pháp có thể làm mất hàng do dùng sai kiểu join.

## 11. Bài thực hành: tạo error rate bằng ba lớp và so sánh

### Chuẩn bị

Sử dụng Grafana có Prometheus lab hoặc nguồn tương thích có counter request và nhãn phù hợp. Nếu chưa có dữ liệu, người hướng dẫn có thể cung cấp bảng số minh họa và mô tả kết quả dự kiến; phải ghi rõ phần nào chưa kiểm chứng trên hệ thống thực. Không cần thay đổi cấu hình production.

### Nhiệm vụ

**Phần A — Truy vấn tại nguồn**

1. Xác nhận metric counter request và các labels thực tế. Chọn dịch vụ/môi trường được phép truy vấn.
2. Viết một **PromQL** trả `5xx rate / total request rate` theo cùng `service` và cửa sổ thời gian.
3. Chạy trong Explore, ghi query, unit và kết quả theo thời gian. Kiểm tra không có traffic hoặc thiếu series.

**Phần B — Grafana expressions**

4. Trong một panel mới, tạo **A** = tổng request/s và **B** = request 5xx/s, cùng nhóm nhãn và cửa sổ `rate`.
5. Thêm **Math expression C** = `$B / $A`, hiển thị C theo %; đối chiếu C với cách PromQL ở phần A.
6. Nếu dữ liệu có nhiều route/region, thử gom cả A và B theo cùng nhóm; ghi hiện tượng khi cố tình để một query giữ thêm label (chỉ thay query trong lab) và lý do kết quả có thể sai.

**Phần C — Transformations**

7. Tạo một Table với hai kết quả có trường khóa `route` và các giá trị `requests_per_sec`, `errors_per_sec` tại cùng mốc thời gian. Nếu cần, chuyển time series sang bảng hợp lệ và reduce theo định nghĩa rõ.
8. Dùng **Join by field** và **Add field from calculation**, rồi **Organize fields** để tạo bảng gồm route, traffic, errors và error rate.
9. Thử trường hợp một route chỉ xuất hiện ở A. So sánh inner/outer join và giải thích vì sao ô trống không được tự biến thành 0.

**Phần D — Kiểm chứng**

10. So sánh kết quả ba cách tại một timestamp hoặc cửa sổ chung; nếu lệch, kiểm tra phạm vi, labels, timestamp, phép reduce, mẫu số.
11. Ghi lớp xử lý nào phù hợp để tái sử dụng trong alerting, lớp nào chỉ nhằm trình bày bảng.
12. Chạy ít nhất một tình huống **0 request** hoặc **No Data** bằng dữ liệu mẫu/khung minh họa và mô tả panel nên phản ứng ra sao.

### Mẫu biên bản

| Cách tính | Nơi thực hiện | Đầu vào | Kết quả | Giới hạn/ghi chú |
| --- | --- | --- | --- | --- |
| PromQL ratio | Prometheus | Counter tổng và lỗi | … | Matching nhãn, cửa sổ |
| Math `$B / $A` | Grafana expression | A/B series số | … | Ref IDs, labels, timestamps |
| Table calculation | Panel transformation | Hai bảng/frames | … | Join, thứ tự transforms |

**Tiêu chí đạt:** người học phân biệt được ba nơi xử lý trên cả **giao diện cấu hình lẫn ngữ nghĩa tính toán**, giải thích được khi nào kết quả giống/khác nhau, phát hiện ô dữ liệu thiếu, và không nhầm màu đỏ trên panel với một alert rule đang được đánh giá.

## 12. Câu hỏi tự kiểm tra

**1. Trong PromQL có phép chia hai `sum(rate(...))`. Đó có phải Grafana Math expression không?**  
Không. Đó là toán tử PromQL được Prometheus đánh giá. Grafana Math expression tham chiếu kết quả query bằng Ref IDs như `$B / $A`.

**2. Add field from calculation có thể thay thế một bước tính của Grafana-managed alert không?**  
Không mặc định. Đây là transformation để chuẩn bị dữ liệu cho panel. Alerting cần query/expression được cơ chế đánh giá phía server hỗ trợ.

**3. Vì sao cùng A/B nhưng Math ra kết quả rỗng hoặc bất thường?**  
Có thể do kiểu dữ liệu không tương thích, timestamps không khớp, nhãn ghép khác nhau, thiếu series, hoặc mẫu số không hợp lệ. Kiểm tra từng Ref ID và quy tắc kết hợp.

**4. Dùng Join by field rồi mất một route, có thể kết luận route không có traffic?**  
Không. Inner join có thể loại hàng không có đối ứng; query, nhãn và dữ liệu đầu vào phải được kiểm tra trước.

**5. Khi nào nên chọn PromQL thay vì transformations để tính error rate?**  
Khi numerator/denominator cùng nguồn và có thể tính đúng ở backend, nhất là chỉ số dùng chung, dữ liệu lớn hoặc cần tái sử dụng cho cảnh báo.

**6. Đổi unit sang “Percent (0–1)” có biến 5 thành 0,05 không?**  
Không. Field unit điều khiển cách hiển thị con số, không sửa định nghĩa phép chia. Cần biết tỷ lệ gốc là 0,05 hay 5 rồi chọn unit phù hợp.

## Ghi nhớ

**Query** quyết định lấy và tính gì từ nguồn; **Grafana expression** kết hợp các đầu ra số/time series qua Ref IDs ở lớp xử lý được hỗ trợ; **panel transformation** định hình data frames để người dùng đọc và tương tác với visualization. Ba lớp có thể phối hợp, nhưng không đồng nghĩa về nơi thực thi, quy tắc ghép dữ liệu hay khả năng tham gia alerting. Khi nghi ngờ một chỉ số, hãy truy ngược **từ panel → transformations → expressions → data source queries → dữ liệu gốc**; xác minh nhãn, thời gian, kiểu dữ liệu, mẫu số và mục đích sử dụng trước khi quyết định kết quả đáng tin cậy.
