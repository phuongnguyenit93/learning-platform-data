# Chọn trình dựng truy vấn hoặc chế độ viết mã theo nguồn dữ liệu trong Grafana

## 1. Mục tiêu: chọn cách viết query phù hợp với câu hỏi vận hành

Trong Grafana, một panel chỉ hiển thị đúng khi truy vấn của nó trả về dữ liệu có ý nghĩa. Người thiết kế thường có hai cách xây dựng truy vấn:

- **Trình dựng truy vấn (Builder, visual query editor):** chọn metric, nhãn, bộ lọc, phép tính hoặc trường dữ liệu qua các thành phần giao diện. Công cụ giúp khám phá cấu trúc nguồn và tránh một số lỗi cú pháp.
- **Chế độ viết mã (Code, text editor):** nhập trực tiếp biểu thức của ngôn ngữ truy vấn như **PromQL** cho Prometheus, **LogQL** cho Loki, **TraceQL** cho Tempo hoặc SQL đối với nguồn hỗ trợ. Người viết phải tự kiểm soát ngữ nghĩa, cú pháp, phạm vi và hiệu năng.

Hai chế độ là **hai giao diện soạn truy vấn cho một data source**, không phải hai loại dữ liệu hoặc hai công cụ lưu trữ khác nhau. **Không phải mọi plugin đều có cả Builder và Code**, và tính năng, nhãn nút, khả năng chuyển đổi có thể thay đổi theo phiên bản Grafana cùng plugin.

Trong chương **Truy vấn panel** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`, kỹ năng này giúp người học thiết kế dashboard truy vấn metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sau đó dùng Explore, panels, variables, transformations và liên kết tín hiệu để phân tích sự cố hệ thống.

Sau bài học, người học sẽ biết cách:

1. Chọn Builder hoặc Code dựa trên **ngôn ngữ của data source**, câu hỏi cần trả lời, độ phức tạp và khả năng kiểm chứng.
2. Đọc được truy vấn tương ứng với bộ lọc, phép tổng hợp, khoảng thời gian và đơn vị kết quả.
3. Phân biệt **chế độ biên tập query**, **kiểu query**, **format dữ liệu trả về** và **visualization của panel**.
4. Chạy kiểm chứng trong Explore, đọc lỗi bằng Query inspector và đưa query đã kiểm tra vào dashboard.
5. Nhận diện giới hạn khi dùng variables, Mixed data source và phép chuyển đổi giữa metrics, logs, traces.

## 2. Từ data source đến kết quả panel

Một query trong Grafana không tồn tại tách rời. Nó được cấu hình theo plugin của data source, sau đó được đánh giá trong ngữ cảnh thời gian, biến dashboard và quyền truy cập.

```mermaid
flowchart LR
    D[Data source<br/>Prometheus / Loki / Tempo / SQL]
    E{Query editor<br/>hỗ trợ gì?}
    B[Builder<br/>chọn metric, nhãn, điều kiện]
    C[Code<br/>viết PromQL, LogQL, TraceQL, SQL]
    Q[Query được gửi đi<br/>kèm time range, variables]
    R[Data frames / logs / traces]
    P[Panel<br/>transformations, visualization]
    D --> E
    E -->|Có Builder| B
    E -->|Có Code| C
    B --> Q
    C --> Q
    Q --> R --> P
```

Người thiết kế cần phân biệt **bốn lớp lựa chọn**:

| Lớp | Ví dụ | Nó quyết định điều gì? |
|---|---|---|
| **Data source/plugin** | Prometheus, Loki, Tempo, PostgreSQL | API, kiểu dữ liệu, ngôn ngữ và các khả năng truy vấn |
| **Query editor** | Builder hoặc Code | Cách người dùng tạo/sửa query |
| **Query mode/format** | Range/Instant của Prometheus; logs/metric query của Loki; time series/table của một số plugin SQL | Cách đánh giá và định dạng kết quả, tùy từng nguồn |
| **Panel visualization** | Time series, Table, Stat, Logs, Trace view | Cách Grafana trình bày kết quả; không tự làm query hợp lệ |

Chẳng hạn, chuyển Prometheus từ **Builder sang Code** không biến Range query thành Instant query. Đổi panel từ **Time series sang Table** cũng không làm một truy vấn metric có timestamp trở thành một danh sách sự kiện log.

## 3. Quy tắc chọn Builder hay Code

| Nhu cầu | Khi Builder thường phù hợp | Khi Code thường phù hợp |
|---|---|---|
| Khám phá ban đầu | Chưa biết metric/label, muốn xem gợi ý từ backend | Đã biết chính xác biểu thức hoặc cần chạy thử query có sẵn |
| Bộ lọc đơn giản | Lọc `job`, `service`, `environment` qua giao diện | Cần phối hợp bộ lọc bằng điều kiện, phép nối hoặc biểu thức phức tạp |
| Phép tính có sẵn | `rate`, `sum`, `count`, group by nếu Builder hỗ trợ | Nhiều lớp tổng hợp, xử lý phân vị, phép nối vector, subquery |
| Log exploration | Chọn stream labels, filter/parsers có sẵn trong Loki Builder | Cần LogQL pipeline sâu, `unwrap`, metric query từ log |
| Trace search | Form Search có thuộc tính dịch vụ, thời gian, duration | Truy vấn TraceQL điều kiện nhiều thuộc tính, toán tử/phép kết hợp |
| SQL và nguồn khác | Form chọn bảng, cột, filter/group nếu plugin cung cấp | JOIN, CTE, window function, phép tính có điều kiện |
| Học và cộng tác | Dễ thấy các bộ lọc được chọn, dễ hướng dẫn thao tác | Dễ copy, review, tái sử dụng, quản lý thay đổi dưới dạng văn bản |
| Tối ưu hóa | Hữu ích cho query đơn giản, dễ kiểm tra từng thành phần | Cần tinh chỉnh truy vấn và phân tích chi phí thực thi |

**Không có quy tắc “Builder luôn tốt hơn Code” hoặc ngược lại.** Kết quả cuối mới là điều cần kiểm tra: biểu thức có dùng đúng đại lượng, mẫu số, nhãn, thời gian và đơn vị hay không. Builder chỉ là giao diện; nó không biết mọi giả định về instrumentation hoặc SLO của hệ thống.

Một lộ trình thực dụng là **dùng Builder để khám phá**, kiểm tra dữ liệu, rồi chuyển sang Code **khi biểu thức vượt khả năng của Builder** hoặc nhóm cần quản lý rõ công thức. Nếu plugin không hỗ trợ chuyển đổi hai chiều đầy đủ, hãy sao lưu query hoặc ghi lại các điều kiện trước khi chuyển: biểu thức nâng cao có thể không được Builder biểu diễn nguyên vẹn.

## 4. Thao tác chung trong Explore và Panel editor

### 4.1. Bắt đầu từ Explore

1. Mở **Explore**, chọn data source và xác định khoảng thời gian có dữ liệu thật.
2. Xem plugin cung cấp Builder, Code hay các form truy vấn chuyên biệt. Với plugin có hai chế độ, chọn chế độ thích hợp.
3. Bắt đầu bằng một điều kiện ít ràng buộc, xác nhận backend trả dữ liệu. Thêm lần lượt bộ lọc, phép tổng hợp và nhãn nhóm.
4. Đọc kết quả: tên series, labels, timestamp, giá trị, log fields hoặc span attributes. Kiểm tra đơn vị tại nguồn.
5. Khi cần, mở **Query inspector** hoặc khả năng xem request/response của phiên bản Grafana để xem query sau nội suy, thời gian đáp ứng và lỗi backend.
6. Chuyển query đã kiểm chứng vào panel phù hợp; thiết lập visualization, unit, transformations và mô tả giới hạn.

**Explore** thích hợp để thử nghiệm độc lập; **Panel editor** là nơi ghép query vào dashboard và điều chỉnh các lựa chọn hiển thị. Đừng gỡ một query hỏng bằng cách đổi màu hoặc kiểu biểu đồ trước khi xác minh backend trả đúng dữ liệu.

### 4.2. Những thành phần thường xuất hiện trong panel

| Thành phần | Công dụng | Lưu ý |
|---|---|---|
| **Data source selector** | Chọn plugin/backend cho query | Phải đúng environment, tenant và quyền truy cập |
| **Query A, B, ... / Ref ID** | Định danh từng query trong panel | Ref ID giúp tham chiếu query trong expressions; không phải tên metric |
| **Builder/Code toggle** | Đổi giao diện biên tập nếu được hỗ trợ | Có thể không giữ nguyên biểu thức mà Builder không hỗ trợ |
| **Query options** | Giới hạn bước lấy mẫu, số điểm, cache/timeout tùy tính năng | Đổi resolution có thể đổi cách biểu diễn hoặc tải backend |
| **Time range và variables** | Quy định khoảng thời gian và bộ lọc ngữ cảnh | Panel có thể có time override; tên nhãn ở các nguồn có thể khác |
| **Format / query type** | Ví dụ Prometheus Range/Instant; SQL Time series/Table | Tùy plugin, không đồng nghĩa với chuyển Builder/Code |
| **Transformations** | Xử lý data frame sau truy vấn | Không thay thế được phép tổng hợp đúng tại backend |
| **Visualization + unit** | Biểu đồ, bảng, logs, seconds, bytes, percent | Unit hiển thị phải khớp đại lượng trả về |

Ví dụ, một panel có **Query A** tính tổng request/giây và **Query B** tính số request lỗi/giây. Bạn có thể dùng một biểu thức phù hợp hoặc một query PromQL kết hợp trực tiếp để tính tỷ lệ lỗi; cần rõ query nào đang được áp dụng, có cùng phạm vi và cùng khoảng thời gian hay không.

## 5. Prometheus: từ chọn metric trong Builder đến PromQL trong Code

Prometheus sử dụng **PromQL** để truy vấn metrics. Trong Grafana, trình dựng truy vấn Prometheus thường cho phép chọn metric, label filter, các operation như rate, aggregation hoặc group by; chế độ Code cho phép viết trực tiếp biểu thức.

### 5.1. Bài toán: lưu lượng request theo dịch vụ

Giả sử ứng dụng xuất counter `http_requests_total` với nhãn `service` và `environment`. Ta cần biểu đồ request/giây của từng dịch vụ ở `prod`.

**Tư duy khi dùng Builder:**

1. Chọn data source Prometheus và metric `http_requests_total`.
2. Thêm label filter `environment = prod`. Nếu có biến dịch vụ thì thêm filter `service` với toán tử phù hợp.
3. Thêm operation **Rate** trên counter; chọn khoảng đánh giá phù hợp (trong panel thường có thể dùng macro `$__rate_interval`).
4. Thêm **Sum** và giữ nhóm theo `service` (group by). Thứ tự rate rồi sum quan trọng vì counter có thể reset theo instance.
5. Chạy query dạng **Range** để xem đường lưu lượng theo thời gian.

Biểu thức tương đương trong **Code mode**, khi không dùng biến dịch vụ:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Nếu dashboard có variable `service` và muốn hỗ trợ nhiều giá trị, có thể dùng:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Khi dùng `${service:regex}`, cần chắc variable `service` đã được tạo và giá trị được format thành **regex hợp lệ**. Cú pháp format cụ thể, cách escape và “All” phải được kiểm tra bằng query sau nội suy; không cho rằng mọi plugin format biến giống nhau.

**Ý nghĩa:** `rate()` trên counter trả **requests/second** theo cửa sổ trượt; `sum by (service)` cộng các series cùng dịch vụ. Đây là **lưu lượng**, không phải tổng request trong toàn bộ dashboard time range. Nếu chỉ muốn xem một số tại thời điểm đánh giá, cân nhắc **Instant** và Table/Stat; nếu muốn xu hướng, dùng **Range** với Time series.

### 5.2. Khi Code phù hợp hơn: tỷ lệ lỗi HTTP 5xx

Để tính tỷ lệ request trả status 5xx trên tổng request, phải giữ cùng điểm đo, scope và cửa sổ thống kê giữa tử/mẫu:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod",
    status=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[$__rate_interval])
)
```

Đặt unit của panel là **Percent (0.0–1.0)** vì kết quả có dạng tỷ số `0..1` trong trường hợp dữ liệu đầy đủ và phạm vi tử số nằm trong mẫu số. Không nhân thêm `100` nếu đã chọn unit phần trăm dạng 0–1. Truy vấn có thể không có kết quả hữu ích khi tổng traffic bằng 0, hoặc các series thiếu nhãn trạng thái; **No data không có nghĩa 0% lỗi**.

Builder có thể giúp tạo các phép `rate`/`sum` riêng, nhưng các phép chia nhiều lớp và điều kiện đặc biệt thường dễ kiểm soát hơn trong Code. Dù thao tác bằng Code, phải kiểm tra tên metric, nhãn `status` và cách instrumentation đếm request: backend không tự chứng minh HTTP 5xx đã bao phủ lỗi ở ingress/gateway.

### 5.3. Phân vị độ trễ: tránh sai nghĩa do tổng hợp

Nếu backend xuất **classic histogram** `http_request_duration_seconds_bucket`, p95 toàn dịch vụ có thể viết:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="prod"
      }[$__rate_interval]
    )
  )
)
```

Kết quả có đơn vị **giây**, phù hợp với Time series. Đây là **ước lượng p95 phụ thuộc bucket**. Không lấy trung bình các p95 của từng pod để gọi là p95 toàn dịch vụ. Với native histogram hoặc metric naming khác, biểu thức phải phù hợp cấu trúc thực tế. Code cho phép thể hiện rõ từng bước và giúp review ý nghĩa toán học.

## 6. Loki: Builder lọc log, Code diễn đạt LogQL pipeline

Loki cung cấp **LogQL**, gồm **log query** để trả dòng log và **metric query** để trả chuỗi số được tính từ logs. Điều này rất quan trọng khi chọn loại panel.

### 6.1. Builder giúp khám phá stream và lọc sự kiện

Giả sử Loki đã có stream label `service="checkout"` và `environment="prod"`. Trong Builder, chọn nhãn stream và điều kiện lọc nội dung nếu plugin/phiên bản hỗ trợ; quan sát kết quả trong Explore trước khi thêm pipeline phức tạp.

Trong Code, truy vấn log đơn giản tương đương có thể là:

```logql
{service="checkout", environment="prod"} |= "error"
```

Kết quả là **các dòng log**, mỗi dòng có timestamp, stream labels và nội dung. Bộ lọc `|= "error"` là lọc chuỗi có phân biệt chữ hoa/chữ thường; dòng có `ERROR` viết hoa có thể không khớp. Không gọi một dòng log là một request lỗi HTTP.

Nếu log thực sự là JSON chứa trường `level`, có thể dùng pipeline:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

`| json` trích các trường từ nội dung dòng log; `level="error"` ở đây lọc nhãn/trường sau parse. Nếu log không phải JSON, có trường tên khác hoặc parse lỗi, query phải thay đổi. `service` trong selector phải là **stream label thực tế**; một trường JSON có cùng tên không tự trở thành label được index trong selector.

### 6.2. Code phù hợp với metric query từ logs

Để tính **số dòng log error mỗi giây** trong cửa sổ 5 phút:

```logql
sum(
  rate(
    {service="checkout", environment="prod"}
      | json
      | level="error"
    [5m]
  )
)
```

Kết quả là **lines/second**, có thể dùng với Time series. Cần phân biệt với `count_over_time(...[5m])`, vốn trả **số dòng log ước đếm trong mỗi cửa sổ 5 phút**, không phải tốc độ/giây. Với query metric như trên, một Builder đơn giản có thể chưa hỗ trợ đầy đủ các bước parse, lọc và phép tổng hợp; khi ấy dùng Code và kiểm tra từng đoạn trong Explore.

Khi dữ liệu log ít hoặc pipeline mất log, query vẫn có thể chạy mà không phản ánh đủ lưu lượng request. Đừng lấy **log error lines/s** làm đại lượng thay thế **HTTP 5xx requests/s** nếu chưa đối chiếu nguồn phát và sampling.

### 6.3. Biến dashboard trong Loki

Nếu có variable `service` với một hoặc nhiều lựa chọn, ví dụ selector trong Code:

```logql
{service=~"${service:regex}", environment="prod"} |= "error"
```

Regex matcher `=~` thường phù hợp multi-value; hãy kiểm tra truy vấn sau nội suy khi chọn “All”, đặc biệt nếu label values chứa ký tự có ý nghĩa trong regex. Trong Loki, bộ lọc stream label có tác động lớn đến phạm vi truy vấn: chọn nhãn có cardinality hợp lý giúp giảm số stream phải quét. Không đưa `trace_id` hoặc `request_id` có tính duy nhất rất cao thành stream label chỉ để thuận tiện lọc.

## 7. Tempo: Search/Builder và Code TraceQL có ý nghĩa khác log/metric

Tempo truy vấn **traces**, mỗi trace gồm nhiều span, với resource attributes, span attributes, timestamps, durations và quan hệ parent–child. Trong Grafana Explore, plugin Tempo có thể cung cấp **tra cứu bằng trace ID**, biểu mẫu tìm kiếm theo thuộc tính và **TraceQL**; tên tab và khả năng Builder/Code phụ thuộc phiên bản, không nên giả định mọi bản đều có công tắc Builder/Code giống Prometheus.

### 7.1. Tìm bằng biểu mẫu khi biết thuộc tính

Với điều tra ban đầu, dùng trường tìm theo service, thời gian, duration hay trạng thái span **nếu giao diện của plugin hỗ trợ**. Ví dụ cần tìm traces thuộc service `checkout` trong thời điểm có lỗi:

1. Chọn data source Tempo trong Explore.
2. Chọn kiểu tìm kiếm tương ứng, nhập service `checkout` và time range chứa sự cố.
3. Chạy tìm kiếm, mở trace trong kết quả và quan sát span tree/waterfall, thời lượng và tags.
4. Nếu đã có **trace ID** từ log, tra cứu ID trực tiếp thường chính xác hơn một tìm kiếm rộng.

### 7.2. TraceQL trong Code

Một ví dụ TraceQL lọc resource attribute:

```traceql
{ resource.service.name = "checkout" }
```

Biểu thức tìm traces có span/resource attribute phù hợp trong phạm vi tìm kiếm. Nó **không tạo time series latency p95**, cũng không đảm bảo có mọi request, vì instrumentation, sampling, retention và giới hạn tìm kiếm ảnh hưởng kết quả. Những điều kiện TraceQL nâng cao phải phù hợp phiên bản Tempo đang triển khai; cần thử query trong Explore và kiểm tra trường thuộc tính thực tế.

Truy vấn trace bằng Code thường cần khi biểu thức tìm kiếm vượt form đơn giản, nhưng không nên tự suy ra rằng một trace chậm là đại diện cho toàn bộ lưu lượng. Để tạo metrics từ traces, một số triển khai có **metrics-generator/span metrics/service graphs**; khi đó đầu ra đã là metric có quy tắc thu thập riêng, cần truy vấn và giải thích theo metric tương ứng.

### 7.3. Liên kết log với trace

Nếu log của Loki có `trace_id` và Tempo lưu trace tương ứng, có thể cấu hình **derived fields/data links** để mở trực tiếp trace từ log. Dù panel lấy dữ liệu từ Loki, liên kết vẫn cần Tempo data source đúng, trace ID hợp lệ, quyền truy cập và thời gian lưu giữ phù hợp. Chuyển Builder ↔ Code không tự thiết lập correlation; chính dữ liệu và cấu hình liên kết mới tạo được luồng điều tra.

## 8. Các nguồn SQL và plugin khác: không đồng nhất khả năng biên tập

Một số data source SQL như PostgreSQL, MySQL, Microsoft SQL Server có chế độ dựng truy vấn bằng form và chế độ Code, song chi tiết tùy plugin/phiên bản. Ví dụ, cần đếm số giao dịch mỗi phút từ bảng `orders`:

```sql
SELECT
  date_trunc('minute', created_at) AS time,
  COUNT(*) AS orders_per_minute
FROM orders
WHERE $__timeFilter(created_at)
GROUP BY 1
ORDER BY 1;
```

Ví dụ này dành cho **PostgreSQL trong Grafana**, dùng macro `$__timeFilter(created_at)` được plugin hỗ trợ để nhận time range dashboard; không phải SQL chung cho mọi database và không áp dụng cho Prometheus/Loki/Tempo. Cần bảo đảm kiểu dữ liệu `created_at`, timezone và định dạng kết quả phù hợp time series. Tên `orders`/`created_at` là giả định.

Với SQL, Builder phù hợp khi chọn cột, điều kiện lọc và nhóm đơn giản; Code cần thiết cho **JOIN**, **CTE**, **window functions** hay logic domain phức tạp. Query SQL đọc dữ liệu nên được thực hiện bằng tài khoản **chỉ có quyền cần thiết**. Không chèn trực tiếp giá trị biến chưa được escape vào biểu thức SQL; dùng macro, cách định dạng biến và cơ chế tham số hóa phù hợp plugin.

Với các plugin khác, hãy kiểm tra tài liệu và giao diện riêng thay vì suy rằng “Builder” có cùng chức năng ở tất cả data source.

## 9. Variables, thời gian và query options: ảnh hưởng ở cả Builder lẫn Code

### 9.1. Variables

Giả sử dashboard có variable `service` lấy các giá trị `checkout`, `catalog` từ Prometheus. Nếu người dùng chọn nhiều giá trị, dùng toán tử regex matcher `=~` và định dạng biến phù hợp ngôn ngữ query. Cú pháp `${service:regex}` trong ví dụ PromQL/LogQL minh họa việc format giá trị thành regex.

Những điều cần kiểm tra:

- Giá trị khi chọn **All**: là một regex khớp tất cả, danh sách label values hay chuỗi tùy biến?
- Tên nhãn thực tế: Prometheus có `service` nhưng Loki có thể dùng `service_name`; Tempo có `resource.service.name`.
- Builder và Code có đang tham chiếu **cùng variable** không?
- Biến có ký tự đặc biệt như `.`, `+` hoặc `-` thì nội suy regex có được escape đúng không?
- Có dữ liệu trong time range đã chọn không? Danh sách giá trị từ variable query có thể khác phạm vi của panel.

Variable là **bộ lọc phục vụ truy vấn**, không phải rào chắn phân quyền. Người dùng có quyền chạy query có thể điều chỉnh biểu thức; kiểm soát tenant và quyền truy vấn phải được thực thi ở Grafana/backend/gateway phù hợp.

### 9.2. Time range, Range/Instant và độ phân giải

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Dashboard time range** | Phạm vi dữ liệu quan sát | 30 phút gần nhất |
| **Range query** (Prometheus) | Đánh giá biểu thức tại nhiều mốc trong phạm vi | Đồ thị 5xx ratio theo thời gian |
| **Instant query** (Prometheus) | Đánh giá biểu thức tại một thời điểm | Bảng request/s mới nhất theo service |
| **Range selector** | Cửa sổ dữ liệu bên trong biểu thức PromQL/LogQL | `rate(counter[5m])` |
| **Step / $__interval** | Độ phân giải các điểm truy vấn do Grafana tính cho ngữ cảnh | Bước 30 giây khi xem vài giờ, tùy panel |
| **$__rate_interval** | Macro Grafana cho cửa sổ `rate()` Prometheus | Chọn khoảng hợp lý có xét scrape interval/độ phân giải |
| **Refresh interval** | Tần suất panel gửi query cập nhật | 30 giây, 1 phút... |

Một **Range query trên 1 giờ** có thể dùng **cửa sổ rate 5 phút** cho từng timestamp; đây là hai chiều thời gian khác nhau. Thay đổi độ phân giải hoặc refresh có thể làm số điểm và chi phí thay đổi, không tự thay đổi định nghĩa metric. Với counter, `rate()` cần đủ mẫu scrape; dùng cửa sổ quá ngắn khiến đồ thị đứt hoặc nhiễu.

### 9.3. Chi phí và hiệu năng

Builder không đảm bảo query nhẹ, Code không mặc nhiên nặng. Những yếu tố chi phối là **số series/streams, độ dài time range, bước đánh giá, độ phức tạp phép tính, lượng dữ liệu thô trả về, cardinality** và năng lực backend.

Ví dụ nên làm:

- Với Prometheus, lọc nhãn hữu ích và thực hiện các phép tổng hợp đúng tại backend; tránh yêu cầu hàng triệu series thô chỉ để lấy một Stat.
- Với Loki, chọn selector stream nhãn phù hợp trước khi parse/lọc nội dung log; giới hạn thời gian khi tìm lỗi.
- Với Tempo, đặt time range, service và điều kiện tìm kiếm hợp lý; tra cứu trace ID khi đã biết.
- Với SQL, xem cách query sử dụng index, hạn chế trả quá nhiều hàng; phân biệt aggregation tại database với transformations ở panel.

Khi panel chậm, kiểm tra query được gửi đi và độ trễ ở Query inspector hoặc công cụ backend, rồi tối ưu dựa trên kết quả. **Không đánh giá hiệu năng chỉ qua số dòng mã PromQL/LogQL/SQL**.

## 10. Kết hợp nhiều query và nhiều nguồn trong một panel

Grafana có thể chứa nhiều query `A`, `B` trong một panel. Với một số loại data source và cấu hình, còn có **Mixed data source** để mỗi query dùng nguồn riêng; expressions hoặc transformations có thể kết hợp kết quả khi kiểu dữ liệu tương thích.

```mermaid
flowchart TD
    PA[Query A: Prometheus<br/>request/s theo service]
    PB[Query B: Prometheus<br/>5xx request/s theo service]
    EX[Phép tính tỷ số lỗi<br/>đồng nhất scope, thời gian, nhãn]
    VIS[Time series / Stat<br/>đơn vị percent]
    PA --> EX
    PB --> EX
    EX --> VIS
```

**Lưu ý toán học:** chia `B/A` chỉ đúng nếu hai query có cùng population, cùng phép tổng hợp, căn thời gian phù hợp và mẫu số khác 0. Trong nhiều tình huống, viết trực tiếp **một biểu thức PromQL** hoàn chỉnh có thể dễ kiểm chứng hơn kết hợp các frame ở panel.

Không lấy metrics từ Prometheus chia cho số log lỗi từ Loki rồi đặt tên “HTTP error ratio” nếu chưa chứng minh tương đương giữa các tín hiệu. Logs, metrics và traces khác ngữ nghĩa, sampling, định danh và thời gian. Dùng **data links**/`trace_id` để hỗ trợ điều tra, còn phép tính cần dựa trên đại lượng có quan hệ toán học hợp lệ.

## 11. Quy trình xử lý lỗi khi Builder hoặc Code không cho kết quả đúng

| Triệu chứng | Khả năng cần kiểm tra | Cách tiếp cận |
|---|---|---|
| Builder không thấy metric/label | Sai data source, time range, thiếu scrape, plugin không tải gợi ý | Chạy query đơn giản trong Explore, kiểm tra nguồn thực |
| Code báo lỗi cú pháp | Dùng nhầm ngôn ngữ/plugin, thiếu dấu ngoặc, sai selector hoặc operator | Rút gọn biểu thức rồi thêm từng bước; xem lỗi backend |
| Đổi Code → Builder làm mất công thức | Builder không hỗ trợ biểu thức phức tạp hoặc chuyển đổi không trọn vẹn | Giữ bản query Code đã kiểm chứng; so kết quả trước/sau khi chuyển |
| Query chạy nhưng `No data` | Time range sai, variable nội suy sai, label không khớp, tenant/ingest thiếu | Xem query sau nội suy và chạy từng phần |
| Range có dữ liệu, Instant không có (hoặc ngược lại) | Thời điểm evaluation, lookback, dữ liệu cũ, format/query type | Kiểm tra timestamp dữ liệu, query type, không suy từ visualization |
| LogQL log query hiển thị lỗi trong Time series | Query trả logs, panel kỳ vọng số | Dùng Logs panel hoặc metric query `rate/count_over_time` |
| TraceQL không có kết quả | Thiếu spans/attributes, sampling, retention, search scope | Dùng trace ID biết trước, kiểm tra thời gian và ingest |
| Giá trị tăng gấp 100 lần | Chọn sai percent unit hoặc nhân 100 hai lần | Kiểm tra query raw và panel unit |
| Query chậm hoặc timeout | Quá nhiều series/streams, time range rộng, scan/aggregation nặng | Thu hẹp phạm vi, tối ưu selector, kiểm tra Query inspector |
| Hai query trong panel khó ghép | Khác nhãn, timestamp, kiểu field, thiếu số liệu | Xem từng frame, xác định khóa và ý nghĩa phép ghép |

**Quy trình phân tầng**:

1. Xác định câu hỏi vận hành và **đại lượng** cần trả lời.
2. Chọn data source và xác minh có dữ liệu thật bằng query tối thiểu.
3. Chọn Builder hoặc Code theo khả năng plugin và yêu cầu biểu thức.
4. Thêm lọc → phép tính → group by; ở mỗi bước xem kết quả và đơn vị.
5. Kiểm tra **query type/format**, variables, time range, query options.
6. Đối chiếu kết quả ở Explore và Panel editor; xem raw data trong inspector nếu có khác biệt.
7. Chỉ sau đó cấu hình transformation, visualization, thresholds và data links.

## 12. Bài thực hành: xây hai panel và một đường điều tra sự cố

**Bối cảnh:** dịch vụ `checkout` có bất thường lúc 10:05. Prometheus có metric counter `http_requests_total` với `service`, `environment`, `status`; Loki có log JSON với stream label `service`, `environment` và field `level`; Tempo lưu traces có `resource.service.name`. Đây là **hệ thống giả định**: trước khi áp dụng thực tế, phải khám phá nhãn, metric và sampling thật.

### Yêu cầu

1. Trong Explore, dùng **Prometheus Builder** tìm metric request và bộ lọc `service=checkout`, `environment=prod`. Thêm Rate, Sum, chọn Range; ghi lại query được tạo, kiểm tra unit `requests/s` và nhãn tổng hợp.
2. Chuyển sang **Code**, sửa hoặc viết biểu thức tính tỷ lệ HTTP 5xx ở mục 5.2. Mở Time series panel, đặt **Percent (0.0–1.0)**, thay time range từ 15 phút sang 2 giờ và giải thích vì sao hình dạng đường thay đổi.
3. Dùng **Loki Builder** lọc log `checkout`; trong **Code** viết query lọc `level="error"` từ JSON. So sánh **log query** trả dòng và **metric query** trả `lines/s`. Không gọi nó là 5xx ratio.
4. Trong **Tempo Explore**, thử Search theo service; sau đó chạy TraceQL đơn giản ở mục 7.2. Nếu có `trace_id` ở log, mở trace đó để xem span nào chậm. Ghi rõ những giới hạn do sampling hoặc retention.
5. Tạo một dashboard variable `service` và thay query Prometheus/Loki thành bộ lọc nhiều giá trị an toàn. Kiểm tra lựa chọn `checkout`, `catalog` và `All` bằng việc xem query sau nội suy.
6. Mở Query inspector, ghi nhận query/request thực gửi, response và thời gian truy vấn; thử đưa một điều kiện không có dữ liệu rồi phân biệt lỗi cú pháp với `No data`.
7. Lưu mô tả của từng panel: data source, query mode, ý nghĩa biểu thức, cửa sổ rate, unit, khả năng thiếu dữ liệu. Bảo đảm dashboard có thể được người khác đọc và xác minh.

### Tiêu chí đạt

| Hạng mục | Kết quả cần trình bày |
|---|---|
| Lựa chọn editor | Giải thích vì sao chọn Builder hoặc Code cho **từng nguồn** |
| Prometheus | Query đúng loại counter; Range/Instant phân biệt rõ; unit chuẩn |
| Loki | Tách log records khỏi metric query tính `lines/s` |
| Tempo | Truy vấn traces theo service hoặc trace ID, không nhầm thành p95 |
| Variables | Đúng tên nhãn ở từng backend, multi-value và All được thử |
| Kiểm chứng | Có query chạy trong Explore và cách chẩn đoán query lỗi/No data |
| Vận hành | Panel có mô tả, time range, data links và quyền truy vấn hợp lý |

## 13. Ghi nhớ

**Builder** phù hợp để khám phá và lắp ghép query từ các thành phần plugin hỗ trợ; **Code** phù hợp khi cần toàn quyền diễn đạt và rà soát logic trong PromQL, LogQL, TraceQL hoặc SQL. Chọn chế độ theo **nguồn dữ liệu và mức độ phức tạp của câu hỏi**, sau đó kiểm chứng kết quả bằng Explore, query inspector và đơn vị dữ liệu thực. **Editor, query type, data frame và visualization là những lớp khác nhau**; đổi một lớp không tự sửa sai lớp còn lại. Khi thiết kế dashboard Grafana phục vụ sự cố, phải hiểu ngữ nghĩa metrics–logs–traces, biến lọc, thời gian, phép tổng hợp và quyền truy cập trước khi tin vào đường biểu diễn cuối cùng.
