# Phân biệt tên biến, nhãn hiển thị và giá trị truy vấn

Trên một dashboard Grafana, người trực nhìn thấy dropdown **“Môi trường”**, chọn **“Production”**, nhưng Prometheus thực sự cần bộ lọc `environment="prod"`. Nếu nhầm chữ trên giao diện với giá trị trong query, panel có thể trả rỗng hoặc lọc sai môi trường. Một lỗi tương tự xảy ra khi link từ metrics sang logs truyền tên hiển thị “Checkout API” trong khi Loki chỉ có nhãn `service_name="checkout"`. Bài học này phân biệt những tầng tên gọi ấy để biến dashboard vừa dễ hiểu vừa truy vấn đúng.

Đây là bài thuộc chương **Biến dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm bài là mối liên hệ giữa **định danh biến trên dashboard**, **chữ giao diện** và **giá trị thực mà truy vấn sử dụng**.

Sau bài này, bạn có thể:

- Phân biệt **Name**, **Label** của một biến với **Text**, **Value** của từng lựa chọn.
- Giải thích vì sao `${env}` và `${env:text}` có thể cho kết quả khác nhau.
- Tạo Custom variable có cặp text/value và Query variable có `__text`/`__value` khi nguồn hỗ trợ.
- Dùng các Values với PromQL, LogQL, TraceQL và SQL đúng kiểu, formatter và label name.
- Kiểm tra multi-value, Include All, biến phụ thuộc và giá trị mặc định.
- Truyền biến qua URLs bằng **Name của biến đích** và Value phù hợp.
- Đọc query đã nội suy trước khi kết luận panel trống là do dịch vụ không có dữ liệu.

## 1. Bốn thuộc tính của một dropdown

Giả sử dashboard có variable:

| Thuộc tính | Ví dụ | Vai trò |
| --- | --- | --- |
| **Name** | `env` | Định danh biến để tham chiếu `${env}` |
| **Label** | Môi trường | Tiêu đề của bộ chọn mà người dùng nhìn thấy |
| **Option Text** | Production | Tên lựa chọn hiển thị trong danh sách |
| **Option Value** | `prod` | Mã được dùng khi nội suy vào query |

Khi chọn “Production”, PromQL:

```promql
up{environment="${env}"}
```

cần được nội suy theo Value thành:

```promql
up{environment="prod"}
```

Trong khi `${env:text}` dùng chữ **Production** cho tiêu đề hoặc văn bản được Grafana hỗ trợ. Đưa `Production` vào selector của backend chỉ có `environment="prod"` sẽ làm query không khớp. **Name/Label thuộc về cấu hình biến; Text/Value thuộc về mỗi option.**

```mermaid
flowchart LR
    N["Name: env"] --> Q["Tham chiếu biến"]
    L["Label: Môi trường"] --> UI["Bộ chọn dashboard"]
    T["Text: Production"] --> UI
    V["Value: prod"] --> Q
    UI -. "Chọn option" .-> V
    Q --> I["Grafana nội suy"]
    I --> P["Prometheus: environment=prod"]
    V --> U["Link: var-env=prod"]
```

### “Label” của Grafana khác label trong telemetry

| Lớp | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Grafana variable Name | `app` | Định danh biến |
| Grafana variable Label | Dịch vụ | Chữ của dropdown |
| Option Text | Checkout API | Chữ của lựa chọn |
| Option Value | `checkout` | Giá trị định danh cần lọc |
| Prometheus label name | `service` | Thuộc tính của time series |
| Prometheus label value | `checkout` | Giá trị nhãn của time series |
| Loki label name | `service_name` | Thuộc tính của log stream |
| Tempo resource attribute | `service.name` | Thuộc tính của span/resource |

Name `app` có thể lọc Prometheus label `service` qua `service="${app}"`. Hai tên này không bắt buộc giống nhau vì thuộc hai tầng khác nhau. Ngược lại, đặt Name là `service` không tự ánh xạ đúng nhãn cho Loki/Tempo.

## 2. Name: định danh tham chiếu trong query và links

Nếu cấu hình Name `service`, có thể tham chiếu `$service` hoặc `${service}`. Dạng có ngoặc nhọn thường rõ hơn khi nội suy nằm trong chuỗi hoặc cần formatter như `${service:regex}`.

**Quy tắc đặt Name:**

1. Không nhập dấu `$` vào Name; Name là `service`, còn `$service` là cú pháp tham chiếu.
2. Dùng tên ổn định, có ý nghĩa: `environment`, `service`, `region`, `cluster`, `namespace`.
3. Tránh tên chung chung như `id`, `value` khi dashboard nhiều biến.
4. Tránh tên trùng built-in variables như `__from`, `__to`, `__range`, `__interval` và `__rate_interval`.
5. Khi đổi Name, kiểm tra mọi panel query, dashboard title, variable phụ thuộc, data link, repeated panel và URL.
6. Giữ Name thống nhất ở những dashboard cần truyền giá trị tự động; nếu Name đích khác, phải ánh xạ rõ.

Ví dụ dashboard đích có Name `environment`, link truyền:

```text
?var-environment=prod
```

Đổi Label từ “Environment” sang “Môi trường” không ảnh hưởng đến link. Nhưng đổi Name đích thành `env` mà không sửa tham số `var-environment` thì link có thể không chọn đúng biến. **URL dùng Name của biến đích, không dùng Label giao diện.**

Biến ẩn vẫn có thể tham gia query. Nếu bộ chọn `environment` bị ẩn với Value `prod`, dashboard vẫn lọc production; ẩn biến không phải cơ chế bảo mật. Quyền truy vấn/tenant phải được kiểm soát ở Grafana và data source/backend.

## 3. Label: chữ hiển thị của bộ chọn

Label nên giải thích *người dùng đang lọc theo chiều nào*, có thể bằng tiếng Việt:

| Name | Label rõ nghĩa |
| --- | --- |
| `environment` | Môi trường |
| `service` | Dịch vụ |
| `region` | Khu vực triển khai |
| `client` | Dịch vụ gọi |
| `server` | Dịch vụ được gọi |
| `namespace` | Kubernetes namespace |

Label chỉ phục vụ cách đọc. Đổi Label “Dịch vụ” thành “Ứng dụng” không thay Option Value `checkout`, không đổi Prometheus label `service`. Trong một số phiên bản Grafana, chế độ hiển thị biến có thể là Label + Value, chỉ Value hoặc ẩn; phải kiểm tra **Current selection** chứ không chỉ chữ trên màn hình.

## 4. Option Text và Option Value

Text/Value thuộc về từng lựa chọn, không phải hai biến khác nhau.

### 4.1. Custom variable có cặp text:value

Với các phiên bản Grafana hỗ trợ cách khai báo lựa chọn Custom có key/value:

```text
Production : prod, Staging : staging, Development : dev
```

| Text | Value |
| --- | --- |
| Production | `prod` |
| Staging | `staging` |
| Development | `dev` |

Khi biến Name `env` chọn Staging: dropdown hiện “Staging”; `${env}` thường nội suy `staging`; `${env:text}` dành cho chữ “Staging”; link truyền Value qua `var-env=staging`. Cú pháp hỗ trợ và cách nhập phụ thuộc phiên bản, vì vậy phải xem danh sách options thực tế sau khi lưu.

### 4.2. Query variable với __text và __value

Một số SQL data source Query variables hỗ trợ hai cột đặc biệt `__text` (chữ hiển thị) và `__value` (giá trị):

```sql
SELECT
  display_name AS __text,
  telemetry_service_id AS __value
FROM service_catalog
WHERE enabled = TRUE
ORDER BY display_name;
```

| __text | __value |
| --- | --- |
| Checkout API | `checkout` |
| Inventory API | `inventory` |
| Payment Gateway | `payment` |

Biến Name `app` chọn “Checkout API” sẽ cần Value `checkout` trong query lọc `service="checkout"`, trong khi `${app:text}` nhằm hiển thị “Checkout API”.

**Lưu ý:** `__text`/`__value` không phải một hợp đồng chung cho mọi plugin hoặc mọi loại variable. Variable lấy danh sách label values từ Prometheus thường có Text = Value trừ khi có cơ chế mapping riêng được hỗ trợ. Hai options có cùng Text cũng dễ gây nhầm; nên thêm cluster/environment vào chữ hiển thị để phân biệt.

### 4.3. Khi Text và Value bằng nhau

Một lựa chọn `checkout` có Text = Value vẫn hợp lệ. Lúc ấy `${app}` và `${app:text}` có thể hiện cùng chữ trong trường hợp một option, nhưng **khác ý nghĩa**. Muốn kiểm tra sự khác nhau, tạo Text “Checkout API” với Value `checkout` thay vì chỉ thử lựa chọn giống hệt.

## 5. Formatter và nội suy biến

Grafana nội suy biến theo cơ chế của data source, formatter và ngữ cảnh. Bảng sau mô tả các formatter thường gặp:

| Biểu thức | Ý nghĩa | Mục tiêu |
| --- | --- | --- |
| `$app` hoặc `${app}` | Value theo formatter mặc định | Query thông thường |
| `${app:text}` | Option Text | Panel title và mô tả hiển thị |
| `${app:regex}` | Value được định dạng/escape cho regex | Regex matcher và multi-value |
| `${app:csv}` | Các Values dưới dạng danh sách CSV | Query grammar hỗ trợ danh sách |
| `${app:sqlstring}` | Quoting/escaping chuỗi cho SQL | SQL query source phù hợp |
| `${app:raw}` | Ít hoặc không áp formatter thông thường | Chỉ khi giá trị được kiểm soát, đã kiểm thử |

Với multi-value, `:text` có thể tạo một chuỗi từ các tên hiển thị, **không phải** danh sách ID phù hợp với PromQL. Formatter hỗ trợ có thể khác theo phiên bản/plugin; hãy dùng Query Inspector hoặc chế độ xem query đã nội suy thay vì đoán.

### Ví dụ Text bị dùng sai trong PromQL

Giả sử biến Name `app` đang có Text “Checkout API”, Value `checkout`.

Truy vấn đúng khi backend có `service="checkout"`:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod",
      service="${app}"
    }[$__rate_interval]
  )
)
```

Truy vấn sai ngữ nghĩa:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod",
      service="${app:text}"
    }[$__rate_interval]
  )
)
```

Truy vấn thứ hai có thể tìm `service="Checkout API"` và không khớp series nào. **Không có series** không chứng minh lưu lượng bằng 0; phải xem query sau nội suy.

## 6. Prometheus: một lựa chọn, multi-value và All

Ví dụ metric lab `http_requests_total` có labels `service`, `environment`, `status`. Tên metric/labels phải được xác minh trên hệ thống thật.

### 6.1. Một lựa chọn

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="${app}",
      environment="${env}"
    }[$__rate_interval]
  )
)
```

Khi chỉ chọn một Value, `=` thường phù hợp nếu interpolation và escaping đúng. `$__rate_interval` là biến thời gian built-in dùng trong ngữ cảnh Prometheus, không phải variable dropdown service.

### 6.2. Multi-value

Khi chọn đồng thời `checkout` và `payment`, dùng `=~` với formatter regex:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${app:regex}",
      environment=~"${env:regex}"
    }[$__rate_interval]
  )
)
```

`:regex` xử lý Values phù hợp với regex, gồm escaping ký tự đặc biệt. Nếu Value là `payment.v2`, dấu chấm không được vô tình trở thành wildcard. Kiểm tra query nội suy chỉ khớp đúng các Values đã chọn.

### 6.3. Include All

All có thể đại diện tập tất cả Values hiện có của variable hoặc một **Custom all value** do người tạo định nghĩa. Hai trường hợp không luôn giống nhau:

- All dựa vào options được tải có thể không gồm service mới chưa xuất hiện trong danh sách.
- All với custom value `.*` có thể khớp rộng hơn danh sách options.
- All không có ràng buộc environment/tenant ở query có thể tạo phạm vi ngoài ý muốn.

All **không phải cơ chế phân quyền**. Giới hạn sản xuất và tenant phải được đảm bảo ở backend/quyền, không chỉ trong UI variable.

### 6.4. Biến phụ thuộc

Biến `app` có thể lấy các options theo Value đã chọn của `env`. Khi đổi Production → Staging, danh sách apps có thể refresh; Value `checkout` có thể không còn hợp lệ trong môi trường mới. Kiểm tra thời điểm refresh, current value và query nội suy; một query rỗng do lựa chọn cũ không chứng minh dịch vụ đang offline.

## 7. Loki và Tempo: cùng Value, khác tên thuộc tính

Một variable `app` có thể điều khiển panels metrics, logs và traces, nhưng mỗi nguồn có **tên trường/nhãn riêng**. Không thể chỉ đổi Label của dropdown để Grafana tự dịch các trường đó.

### 7.1. LogQL dùng label của Loki

Giả sử Prometheus dùng `service="checkout"` còn Loki dùng `service_name="checkout"`. Khi `app` là variable multi-value, LogQL minh họa:

```logql
{service_name=~"${app:regex}", environment=~"${env:regex}"} |= "timeout"
```

Truy vấn này tìm các dòng log chứa `timeout` trong streams có nhãn phù hợp. Nếu nhãn Loki thực tế là `app` hoặc `service`, phải đổi selector theo schema của Loki; **Name của Grafana variable không buộc backend dùng tên nhãn giống nó**.

Muốn đếm log có chữ `timeout` trong các cửa sổ 5 phút:

```logql
sum(
  count_over_time(
    {service_name=~"${app:regex}", environment=~"${env:regex}"}
      |= "timeout" [5m]
  )
)
```

Giá trị là số **log lines khớp**, không phải tổng HTTP requests lỗi nếu không có quy ước phát log 1:1. Khi query không có stream kết quả, cần kiểm tra nhãn, time range, ingest và quyền trước khi suy ra không có lỗi.

### 7.2. TraceQL dùng resource attribute

Trong Tempo với TraceQL được hỗ trợ, một truy vấn minh họa cho **một** service đã chọn là:

```traceql
{ resource.service.name = "${app}" }
```

Nếu Value của `app` là `checkout` và resource attribute cũng là `checkout`, query có thể tìm đúng spans. Nhưng tracing có thể dùng `checkout-api`, trong khi Prometheus dùng `checkout`; lúc đó cần **mapping nguồn dữ liệu** rõ ràng. Text “Checkout API” chỉ là chữ giao diện, không tự chuyển đổi thành các mã khác nhau cho từng backend.

Với multi-value, không lấy nguyên biểu thức regex của Prometheus thay vào toán tử `=` của TraceQL mà không kiểm tra cú pháp phiên bản. Hãy dùng toán tử/định dạng được TraceQL thực tế hỗ trợ và xác minh query sau nội suy. Trace search rỗng còn có thể liên quan sampling, retention hoặc thiếu instrumentation, không chỉ sai variable.

### 7.3. Một bảng hợp đồng định danh giữa các nguồn

| Vị trí | Thuộc tính | Giá trị kỳ vọng |
| --- | --- | --- |
| Grafana | Name `app`, Label “Dịch vụ” | Text “Checkout API”, Value `checkout` |
| Prometheus | `service` | `checkout` |
| Loki | `service_name` | `checkout` |
| Tempo | `resource.service.name` | `checkout` |

Bảng này chỉ mô tả một hệ thống **đã chuẩn hóa tên dịch vụ**. Nếu thực tế các nguồn dùng IDs khác nhau, tạo bảng ánh xạ hoặc chuẩn hóa telemetry qua instrumentation/collector; không giả định một variable có thể tự chuyển Value theo mọi nguồn.

## 8. SQL: __value có thể là chuỗi, số hoặc mã định danh

Với một Query variable SQL, một option có Text “Checkout API” và Value `checkout` có thể dùng trong truy vấn SQL của panel. Ví dụ một nguồn SQL hỗ trợ `:sqlstring` và macro time filter:

```sql
SELECT
  event_time,
  duration_ms,
  status
FROM request_events
WHERE service_slug = ${app:sqlstring}
  AND $__timeFilter(event_time)
ORDER BY event_time DESC;
```

`${app:sqlstring}` được dùng để định dạng Value thành literal chuỗi theo formatter SQL tương thích, còn `$__timeFilter` là macro thời gian riêng của data source. Schema `request_events` và các trường chỉ mang tính minh họa.

**Các điểm cần kiểm tra:**

- Nếu `__value` là số nguyên hoặc UUID, chọn cú pháp và định dạng tương thích với kiểu cột; không tự gắn quote hay ép số thành chuỗi tùy tiện.
- Nếu bật multi-value, điều kiện so bằng một giá trị `=` có thể phải thay bằng `IN (...)` với formatter và escaping đúng; kiểm tra query đã sinh.
- Tránh dùng `:raw` cho những Values do người dùng nhập để ghép SQL tùy ý, đặc biệt tên bảng/cột hoặc mệnh đề điều kiện.
- Variable không phải cơ chế phân quyền: SQL backend phải thực thi quyền/tenant phù hợp.
- Không đưa token, thông tin cá nhân hoặc mã bí mật vào option Values rồi truyền qua dashboard URLs.

### Value có thể ổn định hơn Text

Tên dịch vụ hoặc tên khách hàng có thể thay đổi theo nghiệp vụ, nhưng mã `service_id` giữ nguyên. Khi làm báo cáo dài hạn, dùng ID ổn định ở Value và tên thân thiện ở Text giúp giảm nguy cơ link cũ trỏ sai chỉ vì đổi tên hiển thị. Ngược lại, **đổi Value thực sự** là thay đổi hợp đồng dữ liệu và phải kiểm thử lại mọi panel và link.

## 9. Dùng Text trong tiêu đề, Value trong truy vấn

Giả sử:

```text
Name: app
Label: Dịch vụ
Selected Text: Checkout API
Selected Value: checkout
```

Trong những vị trí hỗ trợ nội suy variable:

```text
Panel title: HTTP 5xx của ${app:text}
Kết quả hiển thị mong muốn: HTTP 5xx của Checkout API

Query selector: service="${app}"
Query sau nội suy mong muốn: service="checkout"
```

Lưu ý đây là **cú pháp nội suy của Grafana**: title formatter chỉ hữu dụng tại các vị trí/version cho phép, không bảo đảm mọi plugin hỗ trợ formatter đó giống nhau. Thử xem preview và query inspector trên Grafana thực tế.

### Vì sao không dùng Text để lọc backend?

Một Text có thể thay đổi vì dịch thuật hoặc branding: “Checkout API” thành “Dịch vụ đặt hàng”, trong khi telemetry key `checkout` giữ nguyên. Nếu query lọc theo Text, một chỉnh sửa giao diện có thể làm mất dữ liệu. Ngược lại, nếu key backend đổi thành `checkout-api`, phải chủ động cập nhật Value/mapping.

## 10. Data links và dashboard URLs: dùng Name ở đích

Data links giúp người trực chọn một service ở dashboard tổng quan rồi mở dashboard chi tiết, Explore logs hoặc trace. Để đúng phạm vi, link phải giữ **Value có thể lọc**, đúng **Name của biến đích**, time range và data source.

### 10.1. Ví dụ cấu trúc URL

Giả sử dashboard đích có variable Name `service` và `environment`, còn nguồn dùng Name `app` và `env`. Một URL khái niệm là:

```text
https://grafana.example.test/d/checkout-detail/example
  ?var-service=checkout
  &var-environment=prod
  &from=<epoch-milliseconds>
  &to=<epoch-milliseconds>
```

Đây là **mẫu để đọc cấu trúc**, không phải URL dùng trực tiếp vì có dấu xuống dòng và placeholders. Hãy tạo/kiểm chứng link bằng tính năng chia sẻ hoặc trình biên tập data link của Grafana. URL parameter `var-service` nhắm tới **Name của variable trên dashboard đích**, không phải Label “Dịch vụ” và cũng không phải Name `app` của nguồn.

| Variable ở nguồn | Variable ở đích | Parameter cần truyền |
| --- | --- | --- |
| Name `app`, Value `checkout` | Name `app` | `var-app=checkout` |
| Name `app`, Value `checkout` | Name `service` | `var-service=checkout` |
| Name `env`, Text Production, Value `prod` | Name `environment` | `var-environment=prod` |
| Name `region`, Value `ap-southeast-1` | Name `region` | `var-region=ap-southeast-1` |

Nếu dashboard đích chỉ hiểu Value `checkout-api` thay cho `checkout`, đổi Name parameter vẫn chưa đủ; phải có **ánh xạ Value** trước khi link. Dùng `:text` trong URL có thể làm hỏng bộ lọc dù người nhận thấy tên thân thiện.

### 10.2. Truyền nhiều lựa chọn

Với multi-value, Grafana dashboard URLs thường hỗ trợ **lặp tham số `var-<Name>`** cho nhiều giá trị. Ví dụ khái niệm:

```text
?var-service=checkout&var-service=payment
```

Nhưng phải kiểm tra khả năng nạp và cách mã hóa trên phiên bản dashboard đích. Đừng biến một danh sách option Text thành một Value duy nhất có dấu phẩy hoặc dấu cộng nếu đích không hiểu cú pháp đó.

### 10.3. Giữ thời gian và quyền truy cập

Khi chuyển từ Time series sang Explore hoặc dashboard khác, giữ:

- From–To tuyệt đối nếu sự cố đã xảy ra, cùng timezone.
- Service/environment/region/cluster/route theo đúng Values.
- Data source UID hoặc backend/tenant đích.
- Query và calculation window nếu cần tái hiện độ cao rate/latency.
- Quyền truy cập của người nhận; link không tự cấp quyền.

Tránh đặt secret trong URL vì lịch sử trình duyệt, proxy logs và ticket có thể ghi lại đường dẫn. Một link mở được cũng không chứng minh query sau nội suy đã giữ đúng bộ lọc.

## 11. Multi-value, All và options phụ thuộc: các lỗi dễ ẩn

Giả sử biến `app` có các options:

| Text | Value |
| --- | --- |
| Checkout API | `checkout` |
| Inventory API | `inventory` |
| Payment Gateway | `payment` |

Khi chọn Checkout API và Payment Gateway, chuỗi `${app:text}` phục vụ mô tả **hai tên** nhưng không phải một Prometheus label value. Query:

```promql
http_requests_total{service="${app:text}"}
```

có thể không khớp gì. Thay bằng regex matcher với Values:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${app:regex}"
    }[$__rate_interval]
  )
)
```

Với All, cần kiểm tra liệu tập Values đến từ danh sách đã tải hay từ custom regex value; nếu dùng custom All và một filter khác có thể quá rộng, query có thể trả hàng nghìn series. Giữ điều kiện environment/tenant ở backend và tối ưu cardinality.

### Phụ thuộc env → app

Một variable Query `app` có thể tham chiếu Value của `env` để chỉ liệt kê services của môi trường đã chọn. Khi thay `env`, kiểm tra refresh, lựa chọn mặc định và những option không còn hợp lệ; cùng Text “Checkout API” ở hai environments không nhất thiết đại diện cho cùng ID.

### Biến hiển thị và lọc bằng ad hoc filters

**Ad hoc filters** là cơ chế lọc theo field/label mà một số data sources hỗ trợ. Chúng không đồng nghĩa với một variable thường có Name, Label và option Text/Value. Khi query trả ít series hơn dự kiến, kiểm tra cả **ad hoc filters đang hoạt động** và các variables ẩn, không chỉ dropdown dễ thấy.

## 12. Thay Name, Label, Text và Value ảnh hưởng khác nhau

| Thay đổi | Tác động chính | Phải kiểm tra |
| --- | --- | --- |
| Name `app` → `service` | Mất tham chiếu cũ trong query và `var-app` | Queries, titles, links, variables phụ thuộc |
| Label “Dịch vụ” → “Ứng dụng” | Giao diện đổi chữ | Người dùng còn hiểu đúng bộ lọc không? |
| Text “Checkout API” → “Đặt hàng” | Dropdown và `:text` thay đổi | Tiêu đề, mô tả, các link dùng nhầm Text |
| Value `checkout` → `checkout-api` | Tập dữ liệu lọc thay đổi | Backend labels, data links, defaults |
| Custom → Query variable | Cách tải/làm mới options thay đổi | Text/Value, sort, query, quyền nguồn |
| Bật Multi-value/All | Cú pháp query và phạm vi có thể đổi | Regex/list formatter, số series và giới hạn |
| Đổi data source UID | Options và quyền có thể khác | Query variable và panels sau provisioning |

### Khi dùng provisioning

Dashboard JSON được import thành công chưa chứng minh variables hoạt động đúng. Sau khi chuyển lab → production hoặc nâng cấp Grafana, hãy kiểm tra Name, Label, loại variable, option Text/Value, current selection, query variable datasource, Name đích của links và query sau nội suy. Không ghi token hoặc các Values nhạy cảm vào dashboard JSON để thuận tiện triển khai.

## 13. Chẩn đoán khi dropdown đúng chữ nhưng query sai

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Chọn Production, query không có series | Query dùng `${env:text}` thay vì `${env}`; backend có `prod` | Xem selector đã nội suy |
| Đổi Label nhưng selector vẫn cũ | Label chỉ phục vụ UI | Xem Value và Name |
| Chọn nhiều services, query rỗng | Dùng `=` với danh sách hoặc formatter sai | Dùng `=~"${app:regex}"` khi phù hợp |
| All trả quá nhiều series | Custom All regex rộng hoặc danh sách options lớn | Kiểm tra Values và phạm vi backend |
| Query variable SQL hiện ID, không hiện tên | `__text`/`__value` chưa được trả/hiểu đúng | Xem rows và hỗ trợ plugin |
| Hai options nhìn giống nhau | Text không đủ phân biệt | Thêm environment/cluster vào Text |
| Loki trống dù metrics có dữ liệu | Loki dùng `service_name` hoặc ID khác | Xác minh nhãn và Value thực |
| TraceQL trống | Attribute khác, sampling, retention hoặc sai time range | Kiểm tra TraceQL và dữ liệu nguồn |
| Link sang dashboard đích làm mất bộ lọc | `var-app` không khớp Name `service` ở đích | Truyền `var-service` và đúng Value |
| Link giữ tên hiển thị nhưng sai thực thể | Đã truyền Text thay cho Value | So sánh URL và lựa chọn đích |
| Đổi environment thì app vẫn giữ lựa chọn cũ | Variable phụ thuộc không refresh/Value không hợp lệ | Kiểm tra refresh và selected option |
| Panel trống dù query đã đúng cú pháp | Có thể sai time range, datasource, quyền hoặc ingest | Kiểm tra Explore/Query Inspector |

### Checklist kiểm tra

1. Mở cấu hình variable, ghi **Name, Label, Type, current Text, current Value**.
2. Xem query gốc: backend cần **label/field name** nào và định danh theo schema nào?
3. Xem query **sau nội suy** để biết Value, formatter, escaping thực tế.
4. Thử selector với Value literal trong Explore để loại trừ lỗi variable.
5. Thử riêng single option, multi-value và All; kiểm tra lượng series.
6. Mở link đích và đối chiếu Name/Value/time range/data source UID.
7. Nếu không thấy dữ liệu, kiểm tra lỗi backend, quyền, retention, target và ingest; **không tự ép query rỗng thành 0**.

## 14. Tình huống điều tra: từ “Checkout API” sang Loki bị sai Value

**Giả định:** dashboard metrics có:

```text
Name: app
Label: Dịch vụ
Text: Checkout API
Value: checkout
```

Panel Prometheus lọc `service="${app}"` và có dữ liệu. Khi tạo link sang dashboard logs, người làm dashboard dùng Text và tạo:

```text
?var-service=Checkout%20API
```

Trong khi dashboard Loki đích có Name `service` và Value hợp lệ là `checkout`. Link có thể không chọn đúng option hoặc query thành `service_name="Checkout API"`, trả rỗng. Một người trực vội kết luận “checkout không có log lỗi”, nhưng thực chất chỉ mới biết **bộ lọc đã bị truyền sai**.

**Cách xử lý:**

1. Xác minh Name của nguồn là `app`, Name của đích là `service`.
2. Xác minh Value chuẩn của lựa chọn là `checkout`, còn Text chỉ phục vụ UI.
3. Sửa link thành `var-service=checkout`.
4. Kiểm tra LogQL đích lọc `service_name="checkout"` với environment/time range đúng.
5. Mở link từ một lựa chọn khác (ví dụ Inventory API → `inventory`) để kiểm tra tổng quát.
6. Ghi query và kết quả đã nội suy; không suy từ việc link mới có dữ liệu rằng mọi log đều đầy đủ.

| Lựa chọn | Text nguồn | Value nguồn | Name đích | Value đích |
| --- | --- | --- | --- | --- |
| Checkout | Checkout API | `checkout` | `service` | `checkout` |
| Inventory | Inventory API | `inventory` | `service` | `inventory` |
| Production | Production | `prod` | `environment` | `prod` |

## 15. Bài thực hành: kiểm chứng bốn thuộc tính

### Chuẩn bị

Sử dụng Grafana lab với Prometheus. Nếu có Loki/Tempo và SQL source thì mở rộng thực hành; nếu không, dùng Custom variables và ghi rõ phần chưa kiểm chứng trên backend. Không cần tác động hệ thống production.

### Phần A — Cấu hình lựa chọn

1. Tạo Custom variable Name `env`, Label “Môi trường”, với Text/Value **Production/`prod`** và **Staging/`staging`**.
2. Tạo variable Name `app`, Label “Dịch vụ”, với **Checkout API/`checkout`** và **Inventory API/`inventory`**.
3. Ghi vào bảng Name, Label, Selected Text và Selected Value khi chọn Production/Checkout API.
4. So sánh `${app}` với `${app:text}` trong nơi hỗ trợ nội suy; ghi lại giá trị thực quan sát được.
5. Đổi Label nhưng giữ Name/Value; giải thích phần query không thay đổi.

### Phần B — Prometheus

6. Trong Explore, kiểm tra metric/labels hiện có, ví dụ `service` và `environment`.
7. Tạo panel lọc `service="${app}"`, `environment="${env}"`; xem query đã nội suy.
8. Thử `${app:text}` thay vì `${app}` trong lab và giải thích kết quả; trả lại query đúng.
9. Bật multi-value cho `app` và thử `service=~"${app:regex}"`; kiểm tra đúng tập services.
10. Thử All nếu phù hợp; ghi query mở rộng, số series và có giữ đúng environment không.

### Phần C — Links và nhiều nguồn

11. Tạo một dashboard đích có variable Name `service` thay vì `app`.
12. Tạo data link từ nguồn dùng `var-service=checkout` hoặc Value động tương đương được Grafana hỗ trợ; xác minh đích nhận đúng option.
13. Kiểm tra From/To, data source UID và môi trường của link.
14. Với Loki, nếu có, query bằng nhãn `service_name` phù hợp và Value `checkout`.
15. Với Tempo, nếu có, thử TraceQL với một service đã chọn và resource attribute thực.
16. Nếu có SQL lab, tạo Query variable trả `__text`/`__value` và kiểm tra chọn tên hiển thị nhưng lọc bằng ID.

### Phần D — Trường hợp biên

17. Thử một Value chứa dấu chấm hoặc ký tự regex; kiểm tra formatter `:regex`.
18. Thử biến `app` phụ thuộc `env`; khi đổi môi trường xem option hiện tại có còn hợp lệ không.
19. Đổi Name variable trong bản lab và quan sát link/query nào cần sửa.
20. Ghi các tình huống PASS, FAIL và NOT_VERIFIED, không coi một query rỗng tự động là service không có traffic.

### Phiếu kết quả

| Mục kiểm chứng | Ghi nhận |
| --- | --- |
| Grafana version, data source UID | … |
| Variable Name, Label | … |
| Option Text và Value được chọn | … |
| Query trước/sau nội suy | … |
| `${var}` vs `${var:text}` | … |
| Multi-value và All | … |
| Backend label name và Value | … |
| Link dùng `var-<Name đích>` đúng chưa? | … |
| Time range và quyền có được giữ không? | … |
| Trường hợp lỗi và nguyên nhân | … |
| Kết quả | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí hoàn thành:** người học phân biệt được Name, Label, Text, Value trên cả cấu hình lẫn query sau nội suy; lựa chọn “Checkout API” thực sự lọc mã `checkout`; multi-value/All không mở rộng ngoài chủ đích; link sang dashboard dùng đúng Name và Value đích.

## 16. Câu hỏi tự kiểm tra

**1. Variable Name `env`, Label “Môi trường”, Text “Production”, Value `prod`. `${env}` thường dùng gì trong query?**  
Value `prod` theo formatter thông thường. Label và Text phục vụ giao diện.

**2. Làm sao hiện “Production” trong title thay vì `prod`?**  
Dùng `${env:text}` ở vị trí Grafana hỗ trợ nội suy option Text.

**3. Variable Name `app`, Prometheus label name `service`. Có sai không?**  
Không. `service="${app}"` dùng variable `app` để lọc nhãn `service`.

**4. Vì sao chọn nhiều services thường dùng `=~"${app:regex}"`?**  
Regex matcher diễn đạt nhiều Values và formatter giúp escape ký tự regex.

**5. `__text` và `__value` có dùng cho mọi loại variable?**  
Không. Đây là cơ chế của một số Query variable/data sources, nhất là SQL.

**6. Dashboard nguồn gọi biến `app`, đích gọi `service`. URL cần `var-app` hay `var-service`?**  
`var-service`, vì URL dùng Name của biến đích.

**7. Đổi Label “Dịch vụ” thành “Ứng dụng” có làm Value `checkout` đổi thành `checkout-api`?**  
Không. Đổi Label chỉ thay giao diện, không thay Value.

**8. Vì sao All không luôn có nghĩa “mọi dịch vụ production”?**  
All phụ thuộc danh sách options/custom value và điều kiện query; cần kiểm tra môi trường và quyền.

**9. Loki không trả log cho lựa chọn Checkout API. Có thể kết luận không có lỗi không?**  
Không. Trước tiên kiểm tra Value, nhãn Loki, time range, quyền, ingest và retention.

**10. Dùng `:raw` với SQL có thay thế được kiểm soát truy cập backend không?**  
Không. Cần formatter đúng và quyền truy vấn/tenant ở backend, không dựa vào variable.

## Ghi nhớ

**Name chỉ biến nào được tham chiếu; Label đặt tên bộ chọn; Text là chữ của một lựa chọn; Value là định danh được truy vấn sử dụng.** Chúng khác với tên/value của labels trong Prometheus, Loki hoặc attributes của Tempo. Chọn Name ổn định, Label dễ hiểu, Text đủ phân biệt và Value đúng schema; dùng formatter phù hợp khi multi-value, All hay SQL. Khi chia sẻ dashboard, truyền **đúng Value tới đúng Name của biến đích**, giữ time range và kiểm tra query đã nội suy. Một dropdown đẹp chỉ hữu ích khi backend thực sự được lọc đúng dữ liệu.
