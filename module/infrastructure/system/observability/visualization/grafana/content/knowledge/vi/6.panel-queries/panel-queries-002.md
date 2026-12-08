# Tổ chức nhiều truy vấn với định danh tham chiếu A, B và C

## 1. Vì sao một panel cần nhiều truy vấn?

Khi vận hành dịch vụ `checkout`, một câu hỏi thường gặp là **“Trong năm phút gần đây, có bao nhiêu yêu cầu mỗi giây, bao nhiêu yêu cầu lỗi và tỷ lệ lỗi là bao nhiêu?”**. Để trả lời, người xây dựng dashboard có thể tạo ba kết quả:

- **A — Requests/s:** tốc độ tất cả yêu cầu.
- **B — HTTP 5xx/s:** tốc độ yêu cầu thất bại ở phía máy chủ.
- **C — Error rate (%):** tỷ lệ lỗi tính theo `100 × B / A`.

Grafana cho phép đặt **nhiều truy vấn (queries) trong cùng một panel**, nhận diện từng truy vấn bằng **Ref ID** (*reference ID*) như `A`, `B`, `C`. Các Ref ID này giúp người học đọc rõ quan hệ giữa truy vấn nguồn, biểu thức tính toán và dữ liệu hiển thị.

Bài thuộc chương **Truy vấn panel** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**: thiết kế dashboard Grafana để truy vấn, trực quan hóa metrics, logs và traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm tại đây là **tổ chức A/B/C trong một panel** và hiểu khi nào nhiều kết quả có thể kết hợp an toàn.

Sau bài học, bạn có thể:

1. Phân biệt Ref ID, metric, data source, labels, dashboard variable và panel ID.
2. Tạo các truy vấn A/B và một expression C tham chiếu kết quả trước đó.
3. Kiểm tra cách ghép dữ liệu theo **nhãn**, **thời gian** và **đơn vị**.
4. Chọn kết quả nào cần hiển thị, khi nào nên tách panel hoặc dùng transformation.
5. Gỡ lỗi No data, mẫu số bằng 0, nhãn không tương thích và phụ thuộc Ref ID bị đứt.
6. Lưu, đối chiếu cấu hình và hiểu tác động của việc đổi Ref ID khi provisioning.

> **Quan trọng:** A, B, C là **định danh truy vấn trong phạm vi một panel**, không phải tên viết tắt của Prometheus, Loki, Tempo và cũng không phải định danh dùng chung cho mọi panel.

## 2. Định danh tham chiếu (Ref ID) là gì?

Khi thêm một truy vấn trong panel editor, Grafana thường gợi ý Ref ID `A`; truy vấn tiếp theo là `B` rồi `C`. Mỗi Ref ID nhận diện một truy vấn hoặc expression trong panel đang chỉnh sửa. Kết quả của một Ref ID có thể được dùng trong expression hoặc một số phép biến đổi phù hợp.

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Ref ID** | `A`, `B`, `C` | Nhận diện một query/expression trong panel |
| **Data source** | `Prometheus-Prod`, `Loki-Prod` | Nơi Grafana lấy dữ liệu |
| **Data source UID** | UID của cấu hình Prometheus | Định danh data source cụ thể trong Grafana |
| **Metric name** | `http_requests_total` | Tên phép đo tại Prometheus |
| **Series label** | `service="checkout"` | Nhận diện chuỗi hoặc chiều phân nhóm |
| **Dashboard variable** | `$service` | Đầu vào thay đổi phạm vi truy vấn |
| **Panel ID** | Một định danh số trong dashboard JSON | Định danh panel trong dashboard |
| **Dashboard UID** | `checkout-overview` | Định danh dashboard trong URL/API |

Ba điểm cần nhớ:

- Ref ID **A ở panel này không phải A ở panel khác**. Ví dụ panel Request Rate có query A, panel Latency cũng có query A nhưng dữ liệu không liên quan.
- Ref ID **không quyết định data source**. A và B có thể cùng lấy dữ liệu Prometheus; C có thể là expression; trong panel khác, A có thể là query Loki.
- Đổi tên `A` thành `X` không đổi metric tại nguồn, nhưng **các expressions đang tham chiếu `$A` phải được kiểm tra và cập nhật**.

### 2.1. Khi nào nên có nhiều query?

Một query đủ dùng khi panel chỉ cần một phép đo, chẳng hạn tổng RPS. Nhiều query có ích khi muốn:

- So sánh hai đại lượng cùng ngữ nghĩa, ví dụ tốc độ request và tốc độ request lỗi.
- Tạo kết quả dẫn xuất `C` từ kết quả `A` và `B`.
- Phân tích nhiều góc nhìn độc lập, ví dụ request rate, errors và p95 latency.
- Nhận nhiều data frames rồi tổ chức chúng bằng transformations hoặc field overrides.
- Kết hợp nguồn dữ liệu khác nhau khi panel và plugin hỗ trợ, với điều kiện hiểu rõ kiểu dữ liệu và ý nghĩa từng nguồn.

**Số truy vấn không phản ánh chất lượng panel**. Nếu một query PromQL duy nhất có thể trả chính xác tỷ lệ lỗi và dễ kiểm chứng hơn, bạn không cần ép thành A/B/C.

## 3. Luồng dữ liệu: query A/B, expression C và visualization

```mermaid
flowchart LR
    P["Panel<br/>Checkout HTTP 5xx (%)"]
    A["Query A<br/>Prometheus: Requests/s"]
    B["Query B<br/>Prometheus: 5xx/s"]
    C["Expression C<br/>100 × B / A"]
    V["Time series / Stat<br/>Unit: Percent 0–100"]
    P --> A
    P --> B
    A --> C
    B --> C
    C --> V
```

Trong ví dụ:

1. Grafana gửi truy vấn A và B tới Prometheus để lấy các kết quả có cùng phạm vi.
2. Grafana **Math expression** ở Ref ID C dùng kết quả A và B theo công thức `100 * $B / $A`.
3. Panel dùng kết quả C để hiển thị tỷ lệ lỗi theo thời gian hoặc dưới dạng stat.

Cần phân biệt bốn lớp:

| Lớp | Ví dụ | Vai trò |
| --- | --- | --- |
| **Data source query** | PromQL hoặc LogQL | Lấy, lọc và tổng hợp dữ liệu tại nguồn |
| **Expression** | `100 * $B / $A` | Tính từ kết quả của Ref IDs khác theo chức năng Grafana hỗ trợ |
| **Transformation** | Reduce, Filter data by query, Organize fields | Sắp xếp, lọc hoặc biến đổi data frames cho panel |
| **Field configuration** | Unit, decimals, thresholds, display name | Quy định cách người xem đọc giá trị |

Biểu thức `$A` hay `$B` thuộc **Grafana Math expression**, không phải biến của PromQL. Viết `$B / $A` trực tiếp trong ô PromQL sẽ không khiến Prometheus tự nhận biết hai Ref ID của Grafana.

## 4. Ví dụ dữ liệu Prometheus cho checkout

Giả sử ứng dụng đã instrument counter và các nhãn sau:

```text
http_requests_total{
  service="checkout",
  environment="prod",
  instance="checkout-01",
  status="200"
}
```

**Đây là metric và các nhãn giả định cho bài học.** Tên thực tế tùy ứng dụng, framework, exporter và thư viện quan sát. Hãy kiểm tra dữ liệu trong Explore trước khi sao chép. Ví dụ cũng giả định một request được đếm một lần theo mã HTTP cuối cùng.

Mở dashboard, chọn khoảng thời gian **30 phút gần nhất** có traffic. Dùng cùng bộ lọc `service=checkout` và `environment=prod` cho cả A và B.

### 4.1. Query A — tổng yêu cầu mỗi giây

Trong panel editor, chọn Prometheus data source rồi nhập query Ref ID **A**:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Ý nghĩa: `rate()` tính tốc độ tăng của counter theo cửa sổ năm phút; `sum by (service)` cộng các series theo dịch vụ. Kết quả là **requests/s**, giữ nhãn `service` để có thể ghép với B.

**Cách xác minh:** thử query trong Explore; nếu không trả series, kiểm tra metric name, labels, khoảng thời gian và khả năng truy cập Prometheus. Nếu truy vấn trả 200, đó là khoảng 200 requests/s theo cửa sổ tính toán, không phải 200 request tổng cộng.

### 4.2. Query B — tốc độ HTTP 5xx

Thêm truy vấn thứ hai với Ref ID **B**, cũng dùng Prometheus:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
```

Ý nghĩa: tổng tốc độ các request có status HTTP 5xx. Query B có cùng nhãn `service` và cùng cửa sổ `rate()` với A, vì vậy đây là **tử số có cùng đơn vị với mẫu số A**.

Nếu app sử dụng `status_code` thay vì `status`, hãy đổi bộ lọc. Nếu không có series 5xx trong khoảng chọn, query B có thể **không trả dữ liệu** thay vì một series chứa `0`. Đó là trường hợp quan trọng khi tính tỷ lệ lỗi.

### 4.3. Query C — biểu thức tỷ lệ lỗi

Trong panel editor, sử dụng tính năng **Add expression → Math** (tên, vị trí có thể khác theo phiên bản). Gán Ref ID **C** cho expression và nhập:

```text
100 * $B / $A
```

Giả sử trong một thời điểm phù hợp, A = **200 requests/s**, B = **6 errors/s**:

\[
C = 100 \times \frac{6}{200} = 3\%
\]

**C ở đây trả giá trị số 3**, nên trong Grafana hãy đặt unit **Percent (0–100)**. Nếu công thức không nhân 100, giá trị sẽ là `0.03`, khi đó mới dùng cách hiển thị **Percent (0.0–1.0)**.

### 4.4. Phép tính đúng cần điều kiện gì?

- **Cùng phạm vi:** A và B cùng service, environment, tập route/instance tương ứng.
- **Cùng kiểu phép đo:** A và B đều là request count **theo giây**, không trộn một bên là counter tích lũy với một bên là rate.
- **Cùng độ chi tiết nhãn:** nếu chia theo service, cả hai phải tổng hợp theo service.
- **Dữ liệu có thể khớp theo thời gian:** các điểm từ hai time series cần timestamp tương thích; có thể phải resample trong tình huống nhiều nguồn hoặc bước lấy mẫu khác nhau.
- **Mẫu số hợp lệ:** không chia cho 0; mất traffic hoặc mất metric phải được diễn giải rõ.
- **Có series tương ứng:** nếu B không có series cho một dịch vụ, C có thể không có kết quả; không tự động xem đó là 0% lỗi.

Chỉ vì expression hợp lệ về cú pháp **không có nghĩa** tỷ lệ đã đúng về nghiệp vụ.

## 5. Có nên dùng C làm PromQL độc lập không?

Có thể tính tỷ lệ lỗi trực tiếp trong một truy vấn Prometheus:

```promql
100 *
sum(rate(http_requests_total{
  service="checkout",
  environment="prod",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",
  environment="prod"
}[5m]))
```

Cách này đặt phép tính ở nguồn, không cần Grafana ghép hai kết quả riêng. Nó phù hợp khi chỉ muốn vẽ error rate. Mô hình **A/B/C với Math expression** thích hợp để học tham chiếu giữa queries và kiểm chứng từng thành phần, hoặc khi thực sự cần nhiều kết quả cho cùng một panel.

Cả hai cách đều phải xử lý tình huống **mẫu số bằng 0**, **thiếu series lỗi**, labels không đúng và metric không đầy đủ. Thay vị trí phép chia không làm những vấn đề đó tự biến mất.

## 6. Ba query A, B, C hoàn toàn độc lập

Ref ID **không bắt buộc thể hiện một phép tính phụ thuộc**. Một panel cũng có thể chứa:

| Ref ID | Truy vấn / đại lượng | Đơn vị |
| --- | --- | --- |
| A | Tổng request rate | requests/s |
| B | HTTP 5xx rate | errors/s |
| C | p95 latency từ histogram | seconds |

Ví dụ query C độc lập, giả định có **classic histogram**:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      environment="prod"
    }[5m])
  )
)
```

Trong cấu trúc này, C **không tham chiếu** `$A` hoặc `$B`. Việc đặt ba query trong cùng panel không làm chúng tự liên quan về công thức.

Hơn nữa, requests/s, errors/s và seconds là **ba đơn vị khác nhau**. Tránh đặt tất cả lên một trục Y không ghi đơn vị; thường rõ ràng hơn khi dùng các panel riêng hoặc bảng với field overrides phù hợp.

## 7. Chọn cách hiển thị kết quả A, B và C

| Mục tiêu | Cách hiển thị phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Theo dõi tỷ lệ lỗi theo thời gian | **Time series** chỉ dành cho C | Unit Percent (0–100), time range, dữ liệu thiếu |
| Đọc nhanh tỷ lệ lỗi hiện tại | **Stat** cho C | Calculation là last/last not null/mean nào, dữ liệu có đủ mới không |
| So sánh A và B | Time series với cùng đơn vị | Legend, thang đo và cùng phạm vi |
| So sánh A, B, C trong một bảng | Table + fields/overrides | Đúng khóa và đơn vị cho từng field |
| Điều tra khi C tăng | Data link tới Explore hoặc dashboard chi tiết | Giữ đúng service, environment, time range |

### 7.1. Ẩn khỏi biểu đồ khác với ngừng tính query

Nếu muốn **chỉ hiển thị C**, bạn vẫn cần A và B tồn tại để expression C có đầu vào. Một số phiên bản Grafana có nút ẩn query khỏi visualization, nhưng hành vi cụ thể cần kiểm tra. Không nên **xóa hoặc vô hiệu hóa** A/B chỉ để làm biểu đồ gọn hơn nếu C vẫn dùng `$A` và `$B`.

Nếu thao tác hide làm expression không còn dữ liệu trong phiên bản đang dùng, hãy chọn một cách tổ chức visualization hoặc transformation khác, đồng thời đối chiếu kết quả trong panel inspector.

### 7.2. Field configuration và tên series

Với A/B/C, có thể cấu hình:

- A: display name “Checkout requests/s”, unit requests/s.
- B: display name “Checkout 5xx/s”, unit errors/s.
- C: display name “Checkout HTTP 5xx (%)”, unit Percent (0–100).

Khi có nhiều services, giữ label `service` trong legend hoặc display name để không tạo nhiều đường cùng tên. **Field overrides** giúp áp dụng unit riêng lên đúng field. Đừng đổi tên series thành “Error Rate” khi thực tế nó là số log lỗi mỗi giây.

## 8. Ghép series theo labels: điểm dễ sai nhất

Math expression có thể xử lý các kết quả chứa nhiều series. Quy tắc ghép dựa trên labels và kiểu dữ liệu; người tạo panel phải xác định rõ **độ chi tiết mà tỷ lệ đang mô tả**.

### 8.1. Đúng: A và B đều theo service

**A — traffic:**

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

**B — lỗi:**

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
```

Kết quả có thể chứa các series `service="checkout"` và `service="payment"` trong cả A và B. C sẽ được tính cho các cặp có khả năng ghép, nhưng nếu B không có series `payment`, không nên coi việc C thiếu `payment` là kết quả 0% đã được xác nhận.

### 8.2. Sai: A theo service, B theo instance

**A:**

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

**B:**

```promql
sum by (service, instance) (
  rate(http_requests_total{status=~"5.."}[5m])
)
```

A và B không cùng mức phân nhóm. Phép chia giữa tổng traffic toàn service và lỗi của từng instance không mô tả “error rate của service” như tên gọi dự kiến. Hãy **sửa B tổng hợp cùng chiều `service`**, hoặc điều chỉnh cả A và B theo `service, instance` nếu thật sự muốn tỷ lệ theo instance.

Ngay cả khi Grafana có quy tắc union/join cho series mang nhãn khác nhau, **không sử dụng chúng như cách tự động xác định phép tổng hợp nghiệp vụ**.

### 8.3. Timestamp và resample

Hai data sources có thể trả time series ở **những timestamp khác nhau**. Khi cần Math expression giữa hai nguồn, một phép tính theo từng điểm phải có cách đồng bộ thời gian rõ ràng. Grafana Expressions hỗ trợ kiểu **Resample** cho các trường hợp thích hợp, nhưng khi thêm bước này phải tạo Ref ID mới cho kết quả resample và thay tham chiếu expression tương ứng.

Để học A/B/C cơ bản, dùng **cùng một Prometheus, cùng time range, cùng cửa sổ rate và cùng thiết lập khoảng thời gian**. Nếu muốn đưa cả hai series về cùng một interval sau đó, phải đánh giá ảnh hưởng tới độ phân giải và ý nghĩa của số đo. Nội suy hay giữ giá trị cũ không tự biến dữ liệu thiếu thành quan sát mới.

### 8.4. Phép chia có đúng đơn vị không?

- `errors/s ÷ requests/s` → tỷ lệ không đơn vị, có thể nhân 100 để đọc %.
- `cumulative errors ÷ requests/s` → đơn vị thời gian, **không phải tỷ lệ lỗi**.
- `log lines/minute ÷ requests/s` → dòng log trên đơn vị request với thang thời gian chưa nhất quán, **không phải error rate**.
- `latency seconds ÷ requests/s` → phép chia có nghĩa khác, không phải phần trăm lỗi.

Nếu panel C thường xuyên lớn hơn 100% dù được định nghĩa là `5xx / total requests`, cần kiểm tra tử/mẫu có cùng tập request, cùng nhãn, cùng khoảng thời gian và cách đếm không trùng lặp.

## 9. Kết hợp Prometheus, Loki và Tempo: ranh giới của A/B/C

Grafana có thể cho phép panel dùng **Mixed data source** hoặc nhiều nguồn theo plugin. Ví dụ:

| Ref ID | Nguồn | Trả về | Cách dùng hợp lý |
| --- | --- | --- | --- |
| A | Prometheus | Request rate | Đo traffic |
| B | Loki | Log lines chứa timeout | Quan sát sự kiện, có thể đếm số log |
| C | Tempo | Traces/spans | Tìm dấu vết thực thi trong Explore |

**LogQL minh họa** đếm các dòng log chứa `timeout` trong cửa sổ năm phút:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Kết quả đo **số dòng log phù hợp**, không đo số HTTP requests lỗi. Một request có thể sinh nhiều log hoặc không ghi log. Vì vậy không được gọi `B / A` là “error rate HTTP 5xx” trong cấu trúc này.

Traces ở Tempo cũng không mặc nhiên là time series có thể chia trực tiếp cho requests/s. Khi cần xem một yêu cầu chậm ở đâu, dùng **Explore và trace waterfall**; nếu muốn metrics từ traces phải có pipeline hoặc nguồn dữ liệu metrics thích hợp.

**A/B/C không tạo liên kết metrics–logs–traces.** Muốn chuyển từ biểu đồ sang logs và traces cần data links, biến/ngữ cảnh có thể truyền, log có `trace_id` khi liên kết tới Tempo, và quyền truy cập phù hợp. Đây là vấn đề khác với phép tính giữa Ref IDs trong panel.

## 10. Tổ chức kết quả bằng transformations

Một panel nhiều query có thể nhận nhiều data frames. Tùy loại dữ liệu, các **transformations** có thể giúp:

| Nhu cầu | Transformation gợi ý | Lưu ý |
| --- | --- | --- |
| Chỉ dùng dữ liệu từ một query để trình bày | Filter data by query (khi có hỗ trợ) | Chọn đúng Ref ID; bảo toàn đầu vào cho expression phụ thuộc |
| Ẩn cột thừa và đổi tên | Organize fields | Không làm thay đổi phép đo tại nguồn |
| Rút chuỗi thời gian thành một giá trị | Reduce | Last, mean, max có ý nghĩa khác nhau |
| Chuyển series labels thành cột | Labels to fields | Nhãn phải còn trong kết quả query |
| Ghép các kết quả thành bảng | Join by field, Merge tùy định dạng | Khóa và phạm vi của các query phải tương thích |
| Thêm một cột tính toán ở bảng | Add field from calculation | Không lẫn với Math expression `$A`, `$B` |

**Expression và transformation không đồng nghĩa.** Expression C tham chiếu A/B theo công thức trước khi panel hiển thị; transformation xử lý data frames để sắp xếp hoặc kết hợp phục vụ visualization. Nếu transformations loại bỏ C hoặc join sai service, panel có thể hiển thị sai dù query A/B/C đều đúng.

Đặc biệt, khi làm bảng chứa request rate theo `service` và error rate theo `service`, phải ghép theo **khóa service**, không ghép theo vị trí hàng; hai nguồn có thể trả thứ tự dòng khác nhau.

## 11. Variables và query options khi có nhiều Ref ID

Khi dashboard dùng biến `$environment` và `$service`, query A có thể trở thành:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Trong đó:

- `$environment` là biến chọn môi trường, giả định chọn một giá trị.
- `${service:regex}` nội suy lựa chọn dịch vụ thành biểu thức regex, thuận tiện khi cho phép chọn nhiều services.
- `$__rate_interval` là macro khoảng rate dành cho Prometheus trong Grafana.

**B phải dùng cùng bộ lọc và macro**, chỉ bổ sung điều kiện chọn HTTP 5xx. Nếu A đang lấy production mà B lấy staging, C có thể vẫn ra một số nhưng không diễn tả tỷ lệ lỗi của một tập request thống nhất.

Các tùy chọn khác cần chú ý:

- **Time range:** cùng một khoảng xem để so sánh A/B; relative time/time shift khác nhau có thể làm hỏng ngữ nghĩa C.
- **Query interval / Min interval:** ảnh hưởng mức độ chi tiết của kết quả theo thời gian.
- **Max data points:** ảnh hưởng độ phân giải trả về/hiển thị theo plugin và nguồn.
- **Instant vs Range:** instant query là giá trị tại thời điểm, khác time series; Math expression phải nhận các kiểu kết quả tương thích.
- **Caching, downsampling, retention:** tùy nguồn dữ liệu; hai kết quả khác nhau chưa chắc là lỗi công thức.

Nhiều query và nhiều series có thể tăng tải. Hãy dùng điều kiện lọc, tổng hợp nhãn hợp lý và chọn mức phân giải phù hợp; khi có thể tính một tỷ lệ đơn giản tại Prometheus, đó cũng là phương án cần cân nhắc.

## 12. Quy trình kiểm tra A/B/C khi panel lỗi

Khi C báo `No data` hoặc cho kết quả bất thường, kiểm tra theo thứ tự:

1. **A có dữ liệu?** Thử query A trong Explore cùng data source và time range. Kiểm tra metric, labels, request rate và nguồn có hoạt động.
2. **B có dữ liệu?** Thử query B; nếu không có, phân biệt “không có series 5xx” với mất nguồn hoặc sai tên nhãn.
3. **Cùng phạm vi?** Đối chiếu service, environment, route, status, cửa sổ rate và kiểu query.
4. **Cùng nhóm nhãn?** Kiểm tra series trả về từ A/B và nhãn nào còn sau `sum by (...)`.
5. **Kiểu và timestamp?** Xác nhận dữ liệu là number/time series như expression cần; kiểm tra bước lấy mẫu, resample nếu cần.
6. **Công thức C?** Đọc lại `100 * $B / $A`, Ref ID có tồn tại, A có bằng 0 không.
7. **Visualization?** Field C có được hiển thị, unit/overrides đúng, transformation có vô tình lọc bỏ không.
8. **Quyền và kết nối?** Nếu query lỗi do data source không truy cập được hoặc credentials, xử lý nguồn và quyền trước.

Công cụ nên dùng là **Explore** để thử từng truy vấn, **Panel inspect / Query inspector** để xem dữ liệu trả về và lỗi theo phiên bản Grafana, **Table view** khi cần kiểm tra các fields/series.

| Hiện tượng | Nguyên nhân hay gặp | Hướng sửa |
| --- | --- | --- |
| C không hiện, A vẫn có | B không có series, labels hoặc timestamp không khớp | Kiểm tra B và phép ghép, không tự coi thiếu dữ liệu là 0 |
| C trả NaN/vô hạn | A bằng 0 hoặc phép chia không hợp lệ | Phân biệt không có traffic, thiếu mẫu và nguồn lỗi |
| C vượt 100% | Tử và mẫu không cùng tập request, đếm trùng, sai nhãn | Kiểm tra ngữ nghĩa và aggregation |
| C hiển thị 300% thay vì 3% | Nhầm scale percent, nhân 100 không đúng chỗ | Chọn thang unit theo kết quả query thật |
| Expression báo không tìm thấy A/B | Ref ID đã đổi/xóa hoặc cú pháp tham chiếu sai | Cập nhật các tham chiếu phụ thuộc |
| Explore đúng nhưng panel trống | Khác filters/time range, transformations hoặc visualization | So sánh dữ liệu trước/sau biến đổi |
| Legend có nhiều đường trùng tên | Display name bỏ mất service/route | Giữ nhãn phân biệt hoặc tách panels |
| Panel tải rất chậm | Nhiều query, nhiều series/high cardinality | Thu hẹp nhãn, range và phép tổng hợp |

## 13. Bài thực hành: tạo panel error rate với A/B/C

**Bối cảnh giả định:** Lab có data source Prometheus, metric `http_requests_total` và nhãn `service`, `environment`, `status`. Hãy thay tên bằng dữ liệu thật của bạn; không đánh giá PASS khi nguồn chưa có dữ liệu.

### Bước 1 — Tạo panel và kiểm tra query A

Mở dashboard thực hành, chọn **Add visualization** hoặc chức năng thêm panel tương ứng, chọn Prometheus. Thêm query A tổng requests/s ở mục 4.1. Dùng khoảng 30 phút có traffic. Ghi lại các series và giá trị tương ứng.

### Bước 2 — Thêm query B

Bấm **Add query**, chọn cùng data source và nhập query B mục 4.2. Xác minh nhãn môi trường/dịch vụ nhất quán và B đang trả 5xx/s. Nếu B không có series, ghi nhận ngay; sẽ cần kiểm tra trường hợp này khi làm C.

### Bước 3 — Thêm expression C

Bấm **Add expression**, chọn **Math**, đặt Ref ID C rồi nhập:

```text
100 * $B / $A
```

Quan sát kết quả C và kiểm chứng với một điểm có A/B rõ ràng. Nếu A = 200, B = 6, C = 3. Cần giải thích tại sao thiếu dữ liệu hoặc A bằng 0 có thể khiến biểu thức không cho một tỷ lệ hữu ích.

### Bước 4 — Cấu hình cách trình bày

Chọn **Time series** để xem xu hướng tỷ lệ lỗi. Đặt C làm kết quả hiển thị chính, unit **Percent (0–100)**, display name “Checkout — 5xx (%)”. Nếu hiển thị A/B cùng C, dùng trục/overrides đúng đơn vị hoặc tách panels. Lưu ý thao tác ẩn query đầu vào không được làm mất kết quả C.

### Bước 5 — Kiểm tra trường hợp biên

| Trường hợp | Kiểm thử | Kỳ vọng |
| --- | --- | --- |
| Có traffic và có 5xx | Chọn khoảng đã biết có lỗi | C khớp `100 × B/A` |
| Có traffic, chưa có 5xx | Quan sát B | Phân biệt 0 và vắng series; không tự công bố 0% |
| Không có traffic | Chọn khoảng có chủ đích | Không coi tỷ lệ không xác định là “khỏe” |
| Nhiều services | Sử dụng biến hoặc nhóm theo service | A/B có nhãn tương ứng, C không ghép sai |
| Đổi Ref ID trong bản nháp | Đổi A → X rồi kiểm tra C | Cần cập nhật `$A` thành `$X` trong expression |
| Sau khi lưu | Save dashboard và reload | A/B/C cùng cấu hình hiển thị còn nguyên |

### Bước 6 — Ghi kết quả

Báo cáo ngắn tối thiểu gồm tên và UID dashboard, data source, time range, query A, query B, biểu thức C, unit hiển thị, tình trạng dữ liệu và ảnh hoặc dữ liệu đối chiếu từ Explore/inspect nếu phù hợp.

**Tiêu chí đạt:** A/B đo đúng tập request, C tham chiếu đúng Ref ID, phép tính/đơn vị khớp, xử lý tình huống không có traffic hoặc thiếu series có thể giải thích được, và cấu hình tồn tại sau khi lưu.

## 14. Cấu hình lâu dài: provisioning, quyền và alerting

Khi dashboard được lưu dưới dạng JSON hoặc quản lý bằng **provisioning**, các query targets thường có trường `refId`. Expression phụ thuộc vào các tên đó. Nếu sửa tên A/B trong JSON, cần xem lại formula của C và các transformations đang dùng dữ liệu từ Ref ID cũ. Giữ Ref ID ổn định giúp giảm lỗi khi cập nhật hoặc kiểm soát phiên bản dashboard.

**Variables không phải cơ chế phân quyền.** Việc ẩn một môi trường trong dropdown không bảo đảm data source không bị truy vấn. Phân quyền truy cập và chỉnh sửa dashboard/folder, cũng như quyền ở hệ thống dữ liệu, phải được thiết kế phù hợp.

Grafana Alerting cũng dùng queries và expressions với Ref ID, nhưng có **điều kiện đánh giá, cửa sổ và cấu hình cảnh báo riêng**. Panel hiển thị tỷ lệ lỗi C không tự động trở thành một alert rule. Nếu cần cảnh báo, cấu hình và kiểm thử riêng theo chức năng alerting đang triển khai.

## 15. Checklist và kết luận

Trước khi chia sẻ một panel nhiều query, kiểm tra:

- **Ref ID** có duy nhất trong panel, và mọi expression tham chiếu còn đúng?
- A/B có cùng **đối tượng**, **time range**, **đơn vị** và **chiều phân nhóm**?
- C có kiểu dữ liệu phù hợp, không chia cho 0 hoặc tự ép dữ liệu thiếu thành 0?
- Các series được ghép đúng labels và timestamps, nhất là khi dùng nhiều nguồn?
- Đơn vị của panel có khớp **giá trị thực**: requests/s, errors/s, giây hay phần trăm?
- Cách ẩn/lọc dữ liệu có giữ được query mà expression cần?
- Truy vấn có thể kiểm chứng trong Explore, nguồn dữ liệu và quyền truy cập có phù hợp?
- Dashboard đã lưu hoặc được cập nhật đúng qua provisioning?

**A, B và C** là công cụ tổ chức quan hệ giữa các truy vấn của một panel: A/B có thể cung cấp hai phép đo đầu vào, C có thể tính giá trị dẫn xuất, hoặc cả ba đều là queries độc lập. Chất lượng dashboard đến từ **định nghĩa phép đo chính xác, tổ chức Ref ID rõ ràng, ghép đúng dữ liệu và trình bày có ngữ cảnh**. Nắm chắc các nguyên tắc này giúp bạn sử dụng Grafana hiệu quả để theo dõi metrics và điều tra sự cố qua logs, traces khi cần.
