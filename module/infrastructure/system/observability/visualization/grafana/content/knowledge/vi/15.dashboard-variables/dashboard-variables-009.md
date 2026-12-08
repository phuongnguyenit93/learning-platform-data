# Dùng biến trong tiêu đề, mô tả, liên kết và phép biến đổi

## Mục tiêu bài học

Một dashboard Grafana có biến `environment`, `service` và `region`. Người vận hành chọn **prod → checkout-api → ap-southeast-1** để điều tra một đợt HTTP 5xx. Các panel truy vấn đúng môi trường, nhưng tiêu đề vẫn ghi *“Errors in staging”*; liên kết sang dashboard chi tiết lại mở mặc định ở service khác; bảng logs hiển thị tất cả routes dù đã chọn một route. Dashboard vẫn chạy, nhưng người xem có thể đưa ra kết luận sai do **ngữ cảnh không được truyền nhất quán**.

Biến dashboard (*dashboard variables*, hay *templating variables*) không chỉ dùng để lọc PromQL, LogQL hoặc SQL. Khi được hỗ trợ ở vị trí tương ứng, biến còn giúp:

- **Tiêu đề** phản ánh dịch vụ, môi trường và khu vực đang được chọn.
- **Mô tả** nêu rõ phạm vi và cách diễn giải dữ liệu đang hiển thị.
- **Dashboard links, panel links và data links** giữ ngữ cảnh khi điều hướng sang dashboard hoặc nguồn tín hiệu khác.
- **Một số transformations** lọc fields hoặc rows theo lựa chọn, nếu trường cấu hình của transformation hỗ trợ nội suy biến.
- **Cấu hình vận hành** giảm số lượng dashboard sao chép thủ công mà vẫn bảo đảm truy vấn đúng phạm vi.

Bài thuộc chương **Biến dashboard** của module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài học, bạn có thể:

1. Phân biệt **tên biến, giá trị nội bộ, nhãn hiển thị**, và giá trị đa chọn/All.
2. Dùng biến trong **panel title, dashboard title hoặc vùng mô tả hỗ trợ nội suy**, không làm mất ngữ nghĩa và phạm vi.
3. Truyền biến cùng time range qua **dashboard links, panel links, data links**, tránh URL sai hoặc mất filters.
4. Chọn cú pháp định dạng thích hợp như `:regex`, `:sqlstring`, `:text`, `:percentencode`, `:queryparam`, thay vì dùng một cách nội suy cho mọi ngữ cảnh.
5. Hiểu **biến dashboard khác biến nội tại của data link** như field, value hoặc timestamp.
6. Dùng biến để điều khiển **những transformation được hỗ trợ**, đồng thời nhận biết khi cần lọc trực tiếp tại query.
7. Kiểm tra tính đúng đắn bằng **Explore, Query inspector, dữ liệu trước/sau transformations và URL preview**.
8. Tránh lộ giá trị nhạy cảm trong URL và không coi biến là biện pháp phân quyền.

> **Nguyên tắc:** Một lựa chọn biến phải được phản ánh **nhất quán từ query → tên panel → mô tả → liên kết → kết quả transformations**. Khi một bước không hỗ trợ biến, đừng giả định Grafana sẽ tự nội suy: hãy thử trên phiên bản đang dùng hoặc đưa logic về nơi thực sự hỗ trợ.

---

## 1. Biến dashboard là gì và được tạo ở đâu?

Một biến là một tên có giá trị được chọn hoặc tính cho dashboard. Người vận hành có thể dùng danh sách thả xuống để thay đổi ngữ cảnh mà không cần sửa từng truy vấn.

Ví dụ:

| Tên biến | Loại thường gặp | Lựa chọn minh họa | Ý nghĩa |
| --- | --- | --- | --- |
| `environment` | Custom/Query | `prod`, `staging` | Môi trường |
| `service` | Query | `checkout-api`, `payment-api` | Dịch vụ |
| `region` | Query/Custom | `ap-southeast-1`, `eu-west-1` | Khu vực |
| `route` | Query phụ thuộc `service` | `/checkout`, `/payment` | Endpoint hoặc route template |
| `datasource` | Data source | Prometheus tương ứng từng tenant | Chọn nguồn truy vấn |
| `window` | Custom/Interval | `5m`, `15m`, `1h` | Cửa sổ tính toán có kiểm soát |

Các giá trị chỉ để minh họa; query variables phải được định nghĩa theo labels/metadata thực tế của data source.

### 1.1. Tạo và cấu hình

Trong Grafana, quy trình thường là:

1. Mở dashboard và khu vực **Settings → Variables** hoặc **Edit → Variables** tùy phiên bản.
2. Chọn **Add variable**.
3. Đặt tên ổn định, ví dụ `environment`.
4. Chọn loại: **Query**, **Custom**, **Text box**, **Constant**, **Data source**, **Interval** hoặc loại được phiên bản hỗ trợ.
5. Đặt query/danh sách giá trị, quy tắc **Multi-value** và **Include All** nếu cần.
6. Cấu hình thời điểm làm mới danh sách lựa chọn, ví dụ khi dashboard tải hoặc time range thay đổi, tùy loại.
7. Lưu variable và chọn giá trị mặc định có ý nghĩa.
8. Kiểm tra các panels có thực sự dùng biến và có xử lý trường hợp không tìm thấy lựa chọn không.

**Không phải mọi nơi hiển thị chữ đều hỗ trợ cú pháp biến**, và không phải mọi loại biến đều có cách format giống nhau. Sau khi tạo biến, phải kiểm tra từng điểm dùng.

### 1.2. Tên biến, giá trị và nhãn

Một Custom/Query variable có thể tách **text** mà người dùng nhìn thấy và **value** đưa vào query.

Ví dụ:

| Text hiển thị | Value thực |
| --- | --- |
| Production | `prod` |
| Staging | `staging` |
| Southeast Asia | `ap-southeast-1` |

Nếu muốn trong tiêu đề hiện “Production” nhưng query vẫn dùng `prod`, phải dùng **đúng dạng nội suy**. Trong Grafana, `${environment:text}` biểu diễn nhãn được chọn khi trường đó hỗ trợ format `:text`; `${environment}` thường dùng giá trị theo cách format mặc định của ngữ cảnh.

Không nên viết “Production” trong tiêu đề rồi giữ nguyên khi người dùng chọn staging. Cũng không nên đưa chữ “Production” vào PromQL khi label thật là `prod`.

### 1.3. Biến phụ thuộc

Ví dụ `route` phụ thuộc `service`:

- Chọn `service=checkout-api`.
- Query tạo danh sách routes chỉ của checkout-api.
- Chọn `route=/checkout`.
- Đổi sang `service=payment-api`.

Khi service thay đổi, giá trị route trước đó có thể không còn hợp lệ. Cần kiểm tra **refresh, sort, current selection và fallback của biến phụ thuộc**. Một panel title ghi route cũ trong khi query đã chuyển service sẽ khiến người xem hiểu nhầm sự cố.

### 1.4. Variable không phải nguồn sự thật về quyền truy cập

Biến `environment=prod` chỉ điều khiển **tham số** của truy vấn/hiển thị. Người dùng có thể xem hoặc sửa URL, hoặc có quyền query data source trực tiếp. Vì vậy, đừng dựa vào một dropdown để bảo vệ dữ liệu production hoặc tách tenant. Việc phân quyền phải nằm ở **backend, data source, folder/dashboard và chính sách tổ chức**.

---

## 2. Cú pháp nội suy biến và khi nào cần định dạng

Các dạng phổ biến:

```text
$service
${service}
${service:regex}
${service:text}
${service:sqlstring}
${service:percentencode}
${service:queryparam}
```

Trong đó:

- `$service` thường thuận tiện cho biến đơn giản trong query.
- `${service}` làm rõ ranh giới tên biến khi đứng cạnh ký tự khác.
- `${service:regex}` được thiết kế cho ngữ cảnh **regular expression**, hữu ích khi chọn nhiều labels trong Prometheus/Loki.
- `${service:sqlstring}` format danh sách giá trị thành các string literals có quoting/escaping phù hợp cho các trường hợp SQL hỗ trợ; vẫn cần chính sách truy vấn an toàn ở backend.
- `${service:text}` lấy **nhãn lựa chọn** cho những nơi cần chữ dễ đọc.
- `${service:percentencode}` dùng khi cần mã hóa giá trị để đưa vào thành phần URL.
- `${service:queryparam}` hữu ích khi tạo query parameters theo quy ước `var-<name>=...` của Grafana, nhất là với multi-select.

Tên và tập format options được hỗ trợ có thể khác theo phiên bản và loại datasource. Với định dạng không được hỗ trợ, Grafana có thể dùng fallback hoặc giữ nguyên văn bản. **Kiểm tra kết quả nội suy thực** thay vì chỉ thấy chuỗi mẫu đẹp trong editor.

### 2.1. Format phụ thuộc nơi dùng

| Nơi dùng | Ví dụ | Điều quan trọng |
| --- | --- | --- |
| PromQL label matcher | `service=~"${service:regex}"` | Multi-select phải thành regex an toàn, đúng label |
| Loki stream selector | `service=~"${service:regex}"` | Chọn đúng stream labels, tránh match rộng |
| SQL `IN (...)` | `IN (${service:sqlstring})` | Đúng quoting cho danh sách chuỗi |
| Panel title | `HTTP 5xx — ${service:text}` | Tên đọc được, không hiển thị giá trị kỹ thuật khó hiểu |
| Link parameter | `var-service=${service:percentencode}` | Encoding và multi-select cần xử lý |
| URL nhiều biến | `${service:queryparam}` | Kiểm tra tham số `var-service` tạo ra |
| Data link tới dòng dữ liệu cụ thể | `${__data.fields["trace_id"]}` | Biến ngữ cảnh dòng/điểm **khác biến dashboard** |

Đừng chèn `${service:raw}` vào SQL, URL hay regex chỉ vì muốn bỏ ký tự escape. `:raw` tắt nhiều cơ chế format dành cho ngữ cảnh; dễ làm sai multi-select hoặc khiến query bị parse sai.

### 2.2. Multi-value và All làm thay đổi ngữ nghĩa

Một biến `service` cho phép chọn:

- Một giá trị: `checkout-api`.
- Nhiều giá trị: `checkout-api` và `payment-api`.
- **All**: có thể mở rộng thành danh sách các lựa chọn hoặc dùng **Custom all value** tùy cấu hình.

Ví dụ PromQL dùng toán tử regex:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Với nhiều service được chọn, `:regex` thường tạo một pattern thích hợp để match các lựa chọn. Ngược lại, cú pháp `service="${service}"` là phép so sánh bằng chính xác một chuỗi; nó không thay thế được cho trường hợp nhiều giá trị hoặc All một cách đáng tin.

**Rủi ro khi All = `.*`:** Có thể mở rộng truy vấn đến nhiều services/tenants và tốn tài nguyên, hoặc làm panel có quá nhiều series. Cần kết hợp quyền hạn, filter môi trường và quản lý cardinality.

### 2.3. Query variable không phải biến toàn cục của Grafana

Grafana còn cung cấp các biến hoặc macro có ngữ nghĩa riêng, chẳng hạn:

- `$__from` và `$__to`: giới hạn time range; trong nhiều ngữ cảnh interpolation biểu diễn epoch milliseconds.
- `$__interval` và `$__rate_interval`: trợ giúp về độ phân giải/range window trong data source phù hợp, không phải hai biến dashboard do người dùng tự tạo.
- `${__url_time_range}`: biến đặc biệt có thể dùng trong **link context** để truyền phạm vi thời gian.
- `${__all_variables}`: chuỗi có thể dùng trong link để truyền các lựa chọn biến hiện có.
- `${__field.name}`, `${__value.raw}`, `${__value.time}`, `${__data.fields["trace_id"]}`: biến ngữ cảnh field/value/row, thường gặp ở **data links**.

Những biến này **không thể thay thế lẫn nhau**. `${__value.raw}` phụ thuộc điểm/cell được click; nó không phải tên một dashboard variable. Ngược lại, `${service}` phản ánh lựa chọn ở dropdown, không nhất thiết trùng với series cụ thể đang click.

---

## 3. Dùng biến trong tiêu đề panel

### 3.1. Vấn đề tiêu đề tĩnh

Một dashboard theo dõi cả production và staging nhưng panel title cố định:

```text
Checkout errors — production
```

Khi người dùng chọn `environment=staging`, truy vấn có thể thay đúng môi trường nhưng tiêu đề vẫn ghi production. Nếu một screenshot được đưa vào incident report, người xem rất dễ hiểu sai.

Tiêu đề động:

```text
HTTP 5xx — ${service:text} / ${environment:text}
```

Khi chọn Production và checkout-api, panel có thể hiển thị:

```text
HTTP 5xx — checkout-api / Production
```

**Điểm quan trọng:** Điều này chỉ đúng nếu panel title ở phiên bản Grafana đang dùng hỗ trợ nội suy biến theo cú pháp trên. Hãy nhìn kết quả sau khi đổi dropdown chứ không chỉ dựa trên giá trị trong ô editor.

### 3.2. Đặt tên có ý nghĩa đo lường

Tiêu đề động nên nói **đại lượng, nhóm, đơn vị/cửa sổ** nếu thiếu sẽ gây hiểu lầm.

| Tên yếu | Tên rõ hơn |
| --- | --- |
| `Errors` | `HTTP 5xx ratio — ${service:text}` |
| `Latency` | `p95 latency (rolling 5m) — ${service:text}` |
| `Requests` | `Requests/s — ${environment:text} / ${service:text}` |
| `Availability` | `Scrape success by instance — ${service:text}` |
| `Region` | `Top 10 error routes — ${region:text}` |

Nếu time picker là **absolute range**, tiêu đề ghi “latest” hoặc “current” có thể gây hiểu lầm. Tên nên mô tả phép tính thực tế chứ không gán mặc định mọi biểu đồ là “đang xảy ra ngay bây giờ”.

### 3.3. Khi chọn nhiều giá trị hoặc All

Nếu dashboard cho multi-select, tiêu đề:

```text
HTTP 5xx — ${service:text}
```

có thể trở thành:

```text
HTTP 5xx — checkout-api + payment-api
```

hoặc một chuỗi hiển thị tương đương, tùy format của phiên bản.

Những điều cần thử:

1. Một service.
2. Hai service.
3. All services.
4. Service không có dữ liệu trong time range.
5. Tên service dài hoặc nhiều lựa chọn gây tràn chiều ngang.

**Đừng dùng một title “checkout-api” cho panel đang tổng hợp nhiều services.** Nếu dữ liệu gộp, dùng chữ “selected services” hoặc một label đại diện theo logic dashboard, không ép title biểu diễn chỉ một dịch vụ.

### 3.4. Phân biệt panel title và series display name

Panel title mô tả **toàn panel**, còn **Display name** trong Standard options/Field overrides mô tả **từng field hoặc series**.

Ví dụ:

- Panel title: `HTTP requests/s — ${environment:text}`.
- Series legends: `checkout-api · ap-southeast-1`, `payment-api · eu-west-1`.

Nếu cả ba series đều được đổi Display name cố định thành `${service:text}` khi đang chọn nhiều services, bạn có thể tạo **legend trùng tên**. Với panel nhiều series, giữ được **identity** theo labels hoặc query alias quan trọng hơn việc nhồi toàn bộ selection vào mỗi legend.

---

## 4. Dùng biến trong mô tả và các vùng văn bản

### 4.1. Panel description phải nói rõ giới hạn của dữ liệu

Ví dụ mô tả mong muốn:

```text
Nguồn: Prometheus.
Môi trường: ${environment:text}.
Dịch vụ: ${service:text}.
Mỗi điểm là error ratio tính từ rate trong cửa sổ 5 phút.
Khi chọn nhiều services, giá trị có thể là tổng hợp theo query.
```

Mô tả như vậy hữu ích khi người xem không biết mẫu số, đơn vị hoặc khoảng tính.

**Lưu ý tương thích:** Việc **panel description** hoặc một ô văn bản bất kỳ có hỗ trợ interpolation đầy đủ hay không phụ thuộc phiên bản và vị trí UI. Không nên giả định mọi Markdown description, annotation hay tooltip tùy biến đều xử lý biến như panel title. Sau khi lưu, mở phần mô tả và thử đổi giá trị variable; nếu còn nguyên chuỗi `${environment:text}`, vị trí đó chưa xử lý biến theo mong muốn.

### 4.2. Dùng Text visualization khi cần nội dung động nhiều dòng

Nếu cần một khối hướng dẫn có nhiều trường hoặc link, **Text visualization** ở chế độ Markdown có thể là lựa chọn phù hợp khi phiên bản đang dùng hỗ trợ nội suy dashboard variables.

Ví dụ nội dung:

```markdown
### Phạm vi điều tra hiện tại

- Môi trường: **${environment:text}**
- Dịch vụ: **${service:text}**
- Khu vực: **${region:text}**

Các panel bên dưới dùng cùng lựa chọn biến nhưng có thể khác
query window hoặc nguồn dữ liệu. Kiểm tra khoảng thời gian và
độ mới của Prometheus, Loki, Tempo trước khi so sánh.
```

Sau khi tạo Text panel:

- Kiểm tra interpolation thực, không chỉ preview của Markdown editor.
- Tránh đưa dữ liệu bí mật vào biến vì Text panel có thể hiển thị nó.
- Không dùng chế độ HTML/JavaScript không được tổ chức cho phép; Grafana có cơ chế sanitization/security riêng.
- Nếu Text panel hỗ trợ links, kiểm tra URL và việc truyền time range.

### 4.3. Mô tả biến động không thay thế mô tả định nghĩa cố định

Một panel cần cả hai lớp:

- **Phần cố định:** “Error ratio = tổng tốc độ HTTP 5xx / tổng tốc độ tất cả HTTP requests, cùng bộ filter”.
- **Phần biến đổi:** “Đang xem service X ở production”.

Nếu chỉ ghi “Error rate của ${service:text}” thì người xem vẫn không biết đó là **% requests**, **requests/s** hay **số dòng log lỗi**.

### 4.4. Dữ liệu động trong annotation

Một **annotation** thường dựa vào query/sự kiện hoặc thông tin dashboard. Việc biến dashboard có được nội suy trong nội dung nhãn/mô tả annotation tùy cơ chế và nguồn. Nếu muốn annotation ghi đúng service:

1. Lọc annotation query bằng biến service nếu nguồn/query hỗ trợ.
2. Kiểm tra label được trả về của annotation.
3. Không dựa vào việc thay nội dung text phía client để xác định sự kiện thuộc service nào.

---

## 5. Ba loại liên kết người học cần phân biệt

Grafana có nhiều cơ chế điều hướng. Tính năng cụ thể và cách tạo phụ thuộc visualization, phiên bản và nguồn dữ liệu.

| Loại | Được kích hoạt ở đâu | Thích hợp | Ngữ cảnh |
| --- | --- | --- | --- |
| **Dashboard link** | Thường nằm trên dashboard | Đi tới dashboard khác hoặc external resource | Lựa chọn variables/time range nếu bật tùy chọn tương ứng |
| **Panel link** | Trong menu/vùng liên kết của panel | Mở runbook, tài liệu hoặc dashboard chuyên biệt | Có thể truyền biến/time range bằng link settings hoặc URL |
| **Data link** | Khi click điểm dữ liệu, thanh, cell hoặc series được hỗ trợ | Drill-down theo **giá trị/label của điểm được chọn** | Có thể có cả dashboard variables và field/value context |

### 5.1. Dashboard link

Một dashboard tổng quan có link sang dashboard `Checkout detail`. Khi người vận hành chọn `environment=prod`, `service=checkout-api`, họ muốn dashboard đích giữ các lựa chọn đó.

Trong phần cấu hình liên kết, các phiên bản Grafana thường có lựa chọn tương tự:

- **Include current time range**.
- **Include current template variable values**.
- Mở trong tab mới nếu muốn.

**Tên và sự hiện diện của các checkbox có thể thay đổi**, nên kiểm tra UI thực và URL sau khi click. Đặc biệt, dashboard đích phải có **các tên biến tương ứng**. Nếu nguồn dùng `environment` nhưng đích dùng `env`, việc “include current variables” không tự hiểu chúng có cùng nghĩa.

### 5.2. Panel link

Một panel `p95 latency` có thể liên kết tới:

- Dashboard phân tích hiệu năng.
- Runbook timeout của service đang chọn.
- Tài liệu deployment hoặc hướng dẫn xử lý sự cố.

Panel link thường không gắn với **một điểm dữ liệu cụ thể**; do đó URL có thể chỉ biết các dashboard variables và time range. Nếu cần link theo một trace ID được click từ một row, **Data link** thường hợp lý hơn.

### 5.3. Data link

Khi một Time series có nhiều routes, click điểm 10:12 của `/checkout` có thể mở một dashboard chi tiết theo route đó, hoặc logs trong khoảng xung quanh timestamp.

Một Data link có thể dùng:

- **Dashboard variables:** lựa chọn hiện tại `environment`, `service`.
- **Field/series context:** tên field hoặc labels của series đang click.
- **Value/time context:** giá trị số, timestamp của điểm được click.
- **Table row context:** giá trị các fields cùng hàng, ví dụ `trace_id`.

Ví dụ mẫu biến dùng trong Data links:

```text
${__field.name}
${__field.labels}
${__field.labels.route}
${__value.raw}
${__value.time}
${__data.fields["trace_id"]}
```

Các biến này phụ thuộc **loại visualization và dữ liệu tại điểm/cell được click**. Nếu field không có label `route`, cú pháp `${__field.labels.route}` không tự tạo ra route. Nếu row không có `trace_id`, link có thể rỗng hoặc sai. Hãy dùng variable picker ở Data link editor khi có và kiểm tra preview trên dữ liệu thật.

---

## 6. Truyền biến qua URL đúng cách

### 6.1. Quy ước `var-<name>`

Trong các URL dashboard Grafana, lựa chọn biến thường được biểu diễn bằng tham số:

```text
var-service=checkout-api
var-environment=prod
var-region=ap-southeast-1
```

Ví dụ URL minh họa (hostname chỉ là ví dụ):

```text
https://grafana.example.invalid/d/checkout-detail/checkout-detail
  ?var-environment=prod
  &var-service=checkout-api
  &from=...
  &to=...
```

Trên một dòng thực tế không được tùy ý chèn xuống dòng hoặc khoảng trắng giữa các tham số; ví dụ tách dòng ở đây chỉ để đọc dễ hơn.

### 6.2. Truyền từ dashboard hiện tại

Một URL template cho dashboard đích có thể dùng:

```text
https://grafana.example.invalid/d/checkout-detail/checkout-detail?${environment:queryparam}&${service:queryparam}&${__url_time_range}
```

**Ý tưởng:**

- `${environment:queryparam}` tạo tham số `var-environment` theo format Grafana đang hỗ trợ.
- `${service:queryparam}` tạo `var-service`; với multi-selection, có thể tạo các tham số cùng tên cho các giá trị được chọn.
- `${__url_time_range}` truyền time range trong ngữ cảnh link nếu built-in có sẵn ở nơi dùng.

Cần xác minh URL được sinh ra trên **Grafana version thực tế** vì không phải mọi vị trí nhập URL nội suy cùng cách. Nếu dùng link editor hỗ trợ **Include current time range** và **Include current template variable values**, có thể ưu tiên chức năng có sẵn thay vì ghép template phức tạp.

### 6.3. Một cách khác: truyền tất cả variables

Trong ngữ cảnh link được hỗ trợ:

```text
https://grafana.example.invalid/d/checkout-detail/checkout-detail?${__all_variables}&${__url_time_range}
```

Cách này tiện khi dashboard nguồn và đích dùng **cùng tên/ý nghĩa variables**.

Nhưng có rủi ro:

- Mang theo cả những variables dashboard đích không dùng.
- Mang giá trị không mong muốn hoặc tên biến trùng nhau.
- Đẩy **giá trị biến nhạy cảm** vào URL, browser history, logs hoặc link chia sẻ.
- Làm URL dài nếu có multi-select nhiều lựa chọn.
- Nếu đồng thời tự thêm `var-service=...`, có thể truyền **trùng** tham số service.

**Không dùng `${__all_variables}` bừa bãi cho mọi external link.** Chỉ truyền các biến cần thiết, đặc biệt khi khác hệ thống hoặc tenant.

### 6.4. URL encode: ký tự đặc biệt và multi-select

Một biến route có giá trị:

```text
/api/v2/orders/{orderId}/confirm-payment
```

Đưa nguyên chuỗi này vào URL có thể gây vấn đề với `/`, `{`, `}`, `?`, `&` hoặc `#`. Dùng chức năng tạo URL của Grafana hay format phù hợp như `:percentencode` để mã hóa **giá trị** theo ngữ cảnh.

Ví dụ về ý tưởng:

```text
...?var-route=${route:percentencode}
```

Với multi-select, một tham số duy nhất có danh sách được nối bằng dấu phẩy **không chắc** tương đương nhiều `var-route=...`. Khi hỗ trợ, `:queryparam` hoặc chức năng include variables của link editor giúp tránh tự đoán cách biểu diễn đa chọn.

**Kiểm tra các trường hợp:** một route, nhiều routes, All, route có `?`/`&`, route có Unicode và route đã được rút gọn để hiển thị.

### 6.5. Preserve time range

Không truyền time range khiến người dùng chọn điểm 10:12 trên dashboard tổng quan nhưng dashboard chi tiết mở “Last 6 hours” mặc định. Tín hiệu sự cố có thể mất trong biển dữ liệu.

Tùy link context, có thể dùng built-ins:

```text
${__url_time_range}
${__from}
${__to}
```

Ví dụ dạng explicit:

```text
?from=${__from}&to=${__to}&${service:queryparam}
```

`$__from`/`$__to` thường biểu diễn thời gian **epoch milliseconds** khi nội suy không format trong nhiều ngữ cảnh; ở một số vị trí có cú pháp date format riêng. Đừng tự thay bằng chuỗi ngày tháng theo timezone nếu chưa kiểm tra format đích chấp nhận.

Khi cần điều tra **một điểm** thay vì cả range đang xem, có thể xây URL dựa trên **timestamp điểm được click** và một cửa sổ trước/sau, nhưng cách tính/phép nội suy phải được link editor/backend hỗ trợ; tránh chèn phép toán chưa được kiểm chứng vào template URL.

---

## 7. Tình huống quan trọng: biến được chọn khác điểm dữ liệu được click

Giả sử dashboard có:

- `service = All`.
- Time series query trả nhiều đường, mỗi đường là một service.
- Người dùng click điểm của **payment-api**.

Nếu Data link chỉ truyền:

```text
${service}
```

thì giá trị là **All** theo dropdown, không phải payment-api đang click. Dashboard đích có thể hiển thị mọi service, trái với ý định drill-down theo điểm.

### 7.1. Lấy identity của series/cell

Nếu series có label `service`, một Data link có thể tham chiếu:

```text
${__field.labels.service}
```

Còn với một Table có cột `service`, có thể tham chiếu field của hàng đang click:

```text
${__data.fields["service"]}
```

**Lưu ý:** Cú pháp và các biến có sẵn phụ thuộc visualization, kiểu link và frame dữ liệu. Có nguồn không truyền labels như kỳ vọng sau transformations. Khi đó kiểm tra lại alias, labels và Data link variable picker.

### 7.2. Ví dụ tư duy về link

Đầu vào:

| Nguồn | Giá trị |
| --- | --- |
| Dropdown service | All |
| Series được click | payment-api |
| Dropdown environment | prod |
| Điểm click | 10:12, HTTP 5xx = 2.4% |

Dashboard chi tiết mong muốn:

| Tham số | Nguồn nên lấy |
| --- | --- |
| `environment` | Dashboard variable `environment` |
| `service` | **Field label** của series được click |
| `time range` | Dashboard range hoặc vùng quanh điểm click theo mục tiêu |
| `metric/route` | Field label hoặc lựa chọn dashboard nếu cùng ngữ nghĩa |

Nếu link truyền sai service, đó là lỗi **truyền ngữ cảnh**, không phải lỗi Prometheus.

### 7.3. Text display khác value/identity

Một biến có text “Payments Service” nhưng value `payment-api`. Nếu dashboard đích filter theo label `service="payment-api"`, URL phải mang **value**, không phải text “Payments Service”.

Ngược lại, panel title nên ưu tiên **text dễ đọc** nếu dashboard hiển thị labels tóm tắt. Không dùng cùng một format mặc định cho title và query/link khi các bên cần định dạng khác nhau.

---

## 8. Dùng biến trong phép biến đổi (Transformations)

Transformations thay đổi **data frames sau khi truy vấn**: lọc fields, đổi tên, join/merge, giảm chuỗi, nhóm dữ liệu, tính toán... Chúng có thể hữu ích để điều chỉnh hiển thị theo biến, nhưng phải phân biệt rõ:

- **Query interpolation:** biến được đưa vào query để data source lọc/tính trước khi trả dữ liệu.
- **Transformation interpolation:** biến được đưa vào **một thuộc tính cấu hình cụ thể** của transformation nếu transformation đó hỗ trợ.
- **Display interpolation:** biến được thay bằng chữ trong tiêu đề, mô tả hoặc link.

**Không có quy tắc rằng mọi transformation đều hỗ trợ dashboard variables ở mọi ô nhập.** Tập tính năng phụ thuộc loại transformation và Grafana version. Hãy kiểm tra tên transformation, biến có được nội suy và output preview thay đổi khi dropdown đổi.

### 8.1. Trường hợp 1: Filter fields by name

Giả sử một query trả các fields số tương ứng với nhiều routes, và tên field/alias đã được chuẩn hóa:

```text
Time
/checkout
/payment
/catalog
/health
```

Dashboard variable `route` cho chọn một hoặc nhiều route. Trong **Filter fields by name**, nếu trường regex của phiên bản hỗ trợ nội suy biến, có thể dùng pattern kiểu:

```regex
^(${route:regex})$
```

Ý định: chỉ giữ numeric fields có tên khớp routes đã chọn.

**Điều kiện để cách này đúng:**

1. Biến route trả giá trị **khớp tên field/alias**, không phải một ID khác.
2. Regex input thực sự hỗ trợ variables.
3. `:regex` được format đúng với multi-select và ký tự đặc biệt như `/`, `{`, `}`.
4. Field `Time` vẫn được giữ khi cần vẽ Time series; một filter chỉ chọn routes mà loại luôn `Time` có thể làm mất trục thời gian.
5. Output preview vẫn có frames hợp lệ và không làm mất các trường định danh dùng trong data links.

Một regex phải giữ cả time field có thể cần điều kiện riêng tùy transformation và kiểu frame. **Đừng copy pattern rồi giả định time field luôn được giữ; kiểm tra output trên dữ liệu thật.**

### 8.2. Trường hợp 2: Filter data by values

Một Table có các rows theo `service`, `region`, `error_ratio`. Người dùng muốn lọc dữ liệu theo biến service.

Nếu **Filter data by values** (hoặc transformation tương đương) trong Grafana version đang dùng **hỗ trợ nội suy biến trong điều kiện so sánh**, bạn có thể cấu hình điều kiện dựa trên lựa chọn. Nhưng:

- Với multi-select, phép **equals một chuỗi** có thể không đủ; cần điều kiện hỗ trợ danh sách/regex hoặc giải pháp khác.
- Nếu transformation không hỗ trợ variable ở vị trí đó, chữ `${service}` có thể được coi là **literal text**.
- Transformation chạy **sau khi dữ liệu được trả về**, nên query đã tải nhiều rows/series trước khi lọc.

Với nguồn SQL/Prometheus/Loki và khối lượng lớn, **ưu tiên lọc ở query** để giảm dữ liệu truy xuất. Dùng transformation cho xử lý presentation khi lượng dữ liệu hợp lý hoặc cấu trúc query không cho lọc dễ dàng.

### 8.3. Trường hợp 3: Rename by regex

Một transformation đổi tên fields có thể dùng regular expression và replacement. Tuy nhiên, việc hỗ trợ variable interpolation ở **regex/replacement** phải được kiểm tra riêng theo phiên bản.

Ví dụ có fields:

```text
checkout-api / requests_per_second
payment-api / requests_per_second
```

Nếu muốn legend chứa tên service, trước tiên cân nhắc:

- **Legend format** của Prometheus query, ví dụ lấy label `service`.
- **Display name** dùng metadata field/labels.
- **Rename by regex** nếu thực sự cần chuẩn hóa hàng loạt tên fields.

Không cần thiết phải đưa dashboard variable vào transformation rename nếu một Display name template ổn định đã giải quyết được vấn đề. Mỗi lớp biến đổi tên thêm vào sẽ làm việc debug và Field overrides khó hơn.

### 8.4. Trường hợp 4: Group/Join/Calculate

Các transformations như **Group by**, **Join by field**, **Add field from calculation** hoặc **Reduce** có logic và input schema riêng. Không nên viết `${service}` vào một biểu thức tính toán tùy ý và kỳ vọng transformation tự hiểu nó là toán hạng.

Nếu cần ngưỡng động từ biến `threshold`:

1. Xác minh transformation/expression đang dùng có chấp nhận variable interpolation hay không.
2. Nếu không, thực hiện logic tại **query**, ví dụ tính toán ở SQL/PromQL theo khả năng và hạn chế bảo mật phù hợp.
3. Hoặc dùng data source/query trả ngưỡng như một field số và thực hiện phép tính trên fields nếu visualization hỗ trợ.
4. Kiểm tra unit, kiểu dữ liệu và hành vi khi biến rỗng hoặc có nhiều values.

**Không đánh đồng variable là chuỗi với numeric field**. Biến `window="5m"` phù hợp làm range selector trong PromQL, nhưng không phải tự động là số 300 trong phép cộng của transformation.

---

## 9. Vì sao nên ưu tiên lọc ở query khi dữ liệu lớn?

Giả sử Loki có hàng triệu logs, nhưng panel cần chỉ một `service`.

**Cách A — Filter ngay trong LogQL:**

```logql
{environment=~"${environment:regex}",service=~"${service:regex}"} |= "timeout"
```

Data source trả về tập logs đã được lọc theo stream selectors.

**Cách B — Truy vấn nhiều services, rồi Filter data by values:** Grafana chỉ bỏ rows/fields sau khi backend đã xử lý/trả kết quả; có thể tốn query/network/browser memory và gặp giới hạn số dòng.

### So sánh

| Tiêu chí | Lọc tại query | Lọc tại transformation |
| --- | --- | --- |
| Vị trí thực thi | Data source / backend | Sau khi Grafana nhận kết quả phù hợp |
| Lượng dữ liệu truyền | Có thể giảm đáng kể | Có thể vẫn lớn |
| Cần hỗ trợ biến? | Query language/plugin phải hỗ trợ | Transformation/property cụ thể phải hỗ trợ |
| An toàn phân quyền | Vẫn cần backend policy | **Không phải** cơ chế giới hạn truy cập |
| Dữ liệu sau lọc | Trả từ nguồn theo điều kiện | Chỉ một góc nhìn đã biến đổi |
| Hữu ích khi | Cardinality/log volume lớn | Data nhỏ, presentation/field selection |

Một transformation lọc một cột nhạy cảm khỏi Table **không có nghĩa dữ liệu đó không đi qua client hoặc người dùng không truy vấn được**. Chỉ dùng permission và backend policy để bảo vệ dữ liệu.

---

## 10. Kết hợp biến trong query với transformation: một ví dụ đúng

### Bối cảnh

Dashboard `Checkout overview` có:

- `environment`: prod, staging.
- `service`: checkout-api, payment-api.
- `route`: /checkout, /payment, /health.
- Panel A: HTTP requests/s theo route.
- Panel B: Table Top 10 routes theo lỗi.
- Panel C: Logs Loki cho service/route đang chọn.

### Query Prometheus

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    route=~"${route:regex}"
  }[$__rate_interval])
)
```

Khi biến chọn một route, backend chỉ trả series liên quan nếu exporter có labels tương ứng.

Nếu muốn **tất cả routes trong query nhưng chỉ hiển thị một số columns** theo lựa chọn, có thể cân nhắc transformation. Tuy nhiên, nếu panel cần giữ Top 10 routes theo lỗi, lọc route từ query **sẽ thay đổi tập được xếp hạng** — đó có thể là hành vi mong muốn hoặc không, tùy câu hỏi.

### Hai câu hỏi khác nhau

1. **“Top 10 routes trong các routes được chọn”**: Query filter `route=~"${route:regex}"` trước `topk`.
2. **“Top 10 routes trên toàn service, tô nổi bật route được chọn”**: Query xếp hạng toàn service; việc làm nổi bật selected route là yêu cầu presentation khác, không nên vô thức lọc bỏ các route ngoài selection.

Cần định nghĩa chính xác trước khi dùng biến trong transformation; nếu không, dashboard có thể trông đúng nhưng trả lời **một câu hỏi khác**.

---

## 11. Kết hợp Prometheus, Loki và Tempo qua liên kết

### 11.1. Prometheus: từ metric spike sang log

Ví dụ query tỷ lệ lỗi:

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    status=~"5.."
  }[$__rate_interval])
)
/
clamp_min(
  sum by (route) (
    rate(http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval])
  ),
  1e-9
)
```

Đầu ra là **fraction 0–1**, chọn Unit Percent (0.0–1.0). Nếu có nhiều route, click một series cần truyền **route của series**, không chỉ dashboard variable nếu đang chọn All.

Trong Data link, có thể dùng các biến label/point context (nếu available) để mở dashboard logs/detail:

```text
environment = ${environment}
service     = ${__field.labels.service}
route       = ${__field.labels.route}
time        = ${__value.time}
```

**Chú ý:** Truy vấn `sum by(route)` trong ví dụ **chỉ giữ label route**, không giữ label service. Do đó `${__field.labels.service}` có thể **không tồn tại**. Nếu service được chọn đơn thì lấy từ dashboard variable; nếu muốn link theo series khi chọn All, query cần giữ service bằng `sum by(service,route)` hoặc có cơ chế khác cung cấp identity.

Đây là một bài học quan trọng: **biến data link không thể lấy lại label đã bị query aggregation loại bỏ**.

### 11.2. Loki: link vào logs đúng phạm vi

Một dashboard logs có query:

```logql
{environment=~"${environment:regex}",service=~"${service:regex}"} |= "timeout"
```

Khi truy cập từ panel metrics, dashboard đích phải nhận đúng lựa chọn `environment/service` và time range. Nếu route là một trường JSON trong logs chứ không phải indexed label, selector phải được thiết kế tương ứng:

```logql
{environment=~"${environment:regex}",service=~"${service:regex}"}
| json
| route=~"${route:regex}"
```

Chỉ dùng ví dụ nếu logs thực sự có field `route` và parser/filters hỗ trợ. Route template phải nhất quán giữa metric label và log field; nếu logs ghi raw URL chứa IDs, không tự giả định route template match trực tiếp.

### 11.3. Tempo: trace ID không phải dropdown service

Một Table logs có field `trace_id`. Để mở trace cụ thể, ưu tiên tạo Data link tới Tempo/Explore dùng **giá trị trace ID của row**, ví dụ:

```text
${__data.fields["trace_id"]}
```

Một variable `service=checkout-api` không đủ để xác định trace cụ thể. Ngược lại, trace ID trong logs chỉ hữu ích nếu hệ thống thực sự propagate trace context, ingest spans vào Tempo và người dùng có quyền.

Hãy kiểm tra:

1. Trace ID có đúng định dạng không?
2. Logs và traces thuộc cùng environment/tenant không?
3. Time range tìm kiếm phù hợp với span timestamps không?
4. Link thực sự lấy trace ID từ **row được click**, không từ một dòng khác?
5. Nếu trace không tìm thấy, có sampling, ingestion delay hoặc retention không?

### 11.4. Links là correlation, không chứng minh nguyên nhân

Metric HTTP 5xx tăng cùng số log timeout, và link mở được trace có DB span chậm. Đó là **bằng chứng bổ sung**, nhưng chưa tự chứng minh DB là nguyên nhân gốc; cần kiểm tra thứ tự thời gian, lỗi connection pool, deploy và các giả thuyết khác.

---

## 12. Biến trong panel title và description: các lỗi ngữ nghĩa phổ biến

| Tình huống | Hiển thị gây nhầm | Cách thiết kế tốt hơn |
| --- | --- | --- |
| Service = All | “Checkout error rate” | “Error rate — selected services” hoặc tên từ `${service:text}` |
| Region = All | “Region ap-southeast-1” cố định | Đưa region selection vào title động |
| Absolute time range 10:00–10:15 | “Current errors” | “Errors in selected time range” |
| SQL query tính SUM 1h | “Last error count” | “Total errors (last 1h)” |
| PromQL `rate` | “Requests in 5m” | “Requests/s, rolling 5m” |
| Loki `count_over_time` | “Failed requests” | “Matching log lines, rolling window” |
| Panel title có biến nhưng query không dùng biến | “Checkout errors” cho dữ liệu payment-api | Đối chiếu query selectors và title |
| Query dùng nhiều services, Display name giống nhau | Legend ba đường đều “Traffic” | Giữ labels trong legend/field name |
| Description không hỗ trợ interpolation | Hiện nguyên chuỗi `${service:text}` | Thử Text panel hoặc mô tả cố định rõ ràng |

### Mẫu title/description

**Title template**:

```text
HTTP 5xx ratio — ${environment:text} / ${service:text}
```

**Description template** (dùng tại nơi hỗ trợ):

```text
Tỷ lệ lỗi = sum(rate(HTTP 5xx)) / sum(rate(all HTTP requests))
trên cùng phạm vi labels.
Môi trường: ${environment:text}.
Dịch vụ: ${service:text}.
Giá trị là fraction 0–1, được định dạng thành % trong panel.
```

Nếu việc nội suy description không hoạt động ở phiên bản đang dùng, thay bằng:

```text
Tỷ lệ lỗi tính từ query hiện tại theo các biến environment/service
đã chọn ở đầu dashboard. Xem title và Query inspector để biết
ngữ cảnh cụ thể.
```

Mô tả tĩnh có thể vẫn tốt nếu **không cố ghi một lựa chọn biến đã lỗi thời**.

---

## 13. Variables và Field overrides: hai cơ chế khác nhau

Biến dashboard **chọn ngữ cảnh hoặc giá trị**; Field overrides **quy định cách fields được định dạng**.

Ví dụ query Prometheus trả series theo region:

```promql
sum by (region) (
  rate(http_requests_total{
    service=~"${service:regex}"
  }[5m])
)
```

Bạn có thể:

- Dùng `service` để lọc query.
- Dùng Display name template hoặc query legend để hiện `region`.
- Dùng Field override theo tên/regex để gán Unit requests/s, Decimals 1.
- Dùng Data link theo field label region để drill-down.

**Biến không tự thay đổi Field override matcher.** Nếu một transformation đổi tên fields khi service khác được chọn, matcher byName có thể không còn match. Khi dashboard dùng multi-select hoặc All, hãy thử cả trường hợp một và nhiều fields.

### Ví dụ xung đột ngầm

Một override chọn field tên chính xác `checkout-api` rồi đặt Unit requests/s. Khi variable `service=payment-api`, field alias thành `payment-api` và không còn match. Panel có thể mất Unit dù query đúng.

Giải pháp:

1. Dùng schema/alias ổn định không phụ thuộc service nếu cần áp cùng Unit.
2. Hoặc dùng matcher theo query/refId hay pattern **đúng với tất cả series cùng đơn vị**, nếu phiên bản hỗ trợ và không bắt nhầm field khác.
3. Kiểm tra Inspector/preview mỗi khi đổi selection.

---

## 14. URL và bảo mật: biến không nên chứa bí mật

Variables có thể xuất hiện trong:

- Query request và data source logs.
- URL `var-name=value` khi truyền giữa dashboards.
- Browser history và bookmarks.
- Link được người dùng copy vào ticket/chat.
- Screenshot, panel title, Text panel, export hoặc cấu hình provisioning.

**Không đặt API tokens, passwords, credentials, session identifiers hoặc PII nhạy cảm trong dashboard variables rồi trông chờ chúng được ẩn.** Biến có thể bị nội suy vào URL hoặc hiển thị.

### 14.1. Chuyển environment không đổi quyền

Nếu người dùng có quyền truy vấn data source production, một dropdown staging/prod chỉ giúp chọn phạm vi tiện lợi. Nếu không có quyền, link truyền `environment=prod` cũng không tự cấp quyền. Cơ chế phân quyền cần được thực thi tại **backend và data source**.

### 14.2. URL injection và lựa chọn tự do

Một **Text box variable** cho phép nhập tự do, có thể chứa `&`, `?` hoặc dấu nháy. Nếu ghép trực tiếp vào URL hoặc query không định dạng phù hợp, cấu trúc có thể bị phá.

Các nguyên tắc:

1. Dùng format/URL encoding phù hợp.
2. Kiểm soát input khi dùng Text box variable trong query.
3. Ưu tiên danh sách giá trị từ nguồn đáng tin khi có thể.
4. Đừng coi `:sqlstring` là một cơ chế bảo vệ SQL injection hoàn chỉnh; dùng quyền SQL chỉ đọc, giới hạn truy vấn và parameterization nếu datasource/API hỗ trợ.
5. Với biến dùng trong regex, dùng `:regex` hoặc logic escaping thích hợp; tránh `:raw` không cần thiết.
6. Kiểm tra link đích theo chính sách tổ chức, không đưa dữ liệu nội bộ sang website ngoài.

### 14.3. Data links có thể lộ trace/log context

Nếu Table có trace ID, user ID hoặc request path, một Data link tự ghép tất cả fields vào URL có thể gửi những giá trị đó tới nơi không cần biết. Chỉ truyền **những fields cần thiết** và giữ nguyên quyền truy cập của ứng dụng đích.

---

## 15. Provisioning và tái sử dụng dashboard

Khi dashboard được quản lý bằng JSON hoặc file provisioning, variables có thể nằm trong phần **templating**, còn title, panel links, data links và transformations nằm ở các phần cấu hình panel khác nhau.

### 15.1. Mẫu cấu trúc khái niệm

```json
{
  "templating": {
    "list": [
      {
        "name": "environment",
        "type": "custom",
        "query": "prod,staging"
      },
      {
        "name": "service",
        "type": "query"
      }
    ]
  },
  "panels": [
    {
      "title": "HTTP 5xx ratio — ${environment:text} / ${service:text}",
      "description": "Tỷ lệ HTTP 5xx trên phạm vi biến được chọn."
    }
  ]
}
```

Đây **không phải dashboard JSON đầy đủ để import**. Mỗi phiên bản Grafana cần thêm IDs, queries, options, datasources, field configs và metadata. Đừng tự chế toàn bộ schema từ ví dụ; hãy **cấu hình trong UI đúng phiên bản → export JSON → kiểm tra diff → provision**.

### 15.2. Quy ước đặt tên variables giữa dashboards

Nếu dashboard nguồn dùng `service` còn dashboard đích dùng `app`, một link truyền `var-service` không thể tự gán cho `app`. Có hai chiến lược:

- **Chuẩn hóa tên variables** dùng chung: `environment`, `service`, `region`, `route`.
- **Map tường minh khi tạo link:** tham số đích `var-app` nhận value của biến nguồn `service` theo cú pháp/encoding phù hợp.

Quy tắc đặt tên giúp sử dụng include current variables an toàn hơn và giảm link bị lỗi khi clone dashboard.

### 15.3. Đổi variable hoặc query có thể làm hỏng nhiều nơi

Khi đổi `service` thành `application`, phải audit:

- Queries PromQL/LogQL/SQL.
- Chained variables như `route`.
- Panel titles và descriptions.
- Dashboard links, panel links, data links.
- Text panels/annotations có interpolation.
- Transformations có dùng variable.
- Dashboard JSON/provisioned templates và test coverage.

Không chỉ kiểm tra panel query còn chạy. Một title hoặc link sai ngữ cảnh thường gây hậu quả **khó nhận ra hơn** vì biểu đồ vẫn có dữ liệu.

### 15.4. Không nhúng giá trị môi trường nhạy cảm vào JSON ví dụ

Đối với mẫu dashboard có thể chia sẻ, dùng data source UID phù hợp từng môi trường, variables mặc định không lộ thông tin nhạy cảm và URLs đã được kiểm tra. Tránh lưu sẵn selection cụ thể từ một tenant khác.

---

## 16. Case study: biến chọn đúng nhưng link và transformation sai

### 16.1. Bối cảnh

Một tổ chức triển khai:

- Prometheus cho metrics `http_requests_total`, `http_request_duration_seconds_bucket`.
- Loki cho application logs với `service` và `environment` labels.
- Tempo cho traces có trace ID.
- Grafana dashboard `Service overview` có variables `environment`, `service`, `route`.

Hệ thống báo lỗi thanh toán lúc 10:12. Người trực ca chọn:

```text
environment = prod
service = checkout-api
route = /checkout
time range = 10:00–10:30
```

### 16.2. Ba lỗi

**Lỗi A — Title không phản ánh selection**

Panel title cố định `“Staging HTTP errors”` dù query thực tế lọc production. Nếu screenshot được gửi đi, người khác có thể xem như bằng chứng staging bị lỗi.

**Lỗi B — Dashboard link mất time range**

Link sang `Service detail` chỉ chứa `var-service=checkout-api`. Dashboard đích mở mặc định Last 6 hours, khiến sự cố 10:12 không được nhấn mạnh.

**Lỗi C — Filter fields transformation không cập nhật**

Table hiển thị routes dùng Filter fields by name regex hard-code `^/payment$`. Người vận hành chọn route `/checkout` nhưng bảng vẫn chỉ hiển thị /payment.

### 16.3. Sửa theo từng lớp

**Bước 1 — Query**

Xác nhận PromQL dùng đúng `environment`, `service` và `route`. Kiểm tra kết quả sau nội suy ở Query inspector. Không sửa title khi thực tế query vẫn truy vấn sai nguồn.

**Bước 2 — Title**

Đổi sang:

```text
HTTP 5xx — ${environment:text} / ${service:text} / ${route:text}
```

Thử lại sau khi thay mỗi dropdown.

**Bước 3 — Description**

Nêu rõ panel đang hiển thị **HTTP 5xx ratio, window 5m, đơn vị %**, với phạm vi biến đã chọn. Chỉ dùng biến trực tiếp trong description nếu UI thực sự nội suy được; nếu không, để mô tả định nghĩa cố định và title cung cấp selection.

**Bước 4 — Link**

Dùng dashboard link editor để bật truyền **time range** và **current variables**, nếu hỗ trợ. Nếu tự tạo URL, kiểm tra cách format `var-...` cùng `${__url_time_range}` ở nơi dùng.

**Bước 5 — Transformation**

Xác minh field names và liệu **Filter fields by name** hỗ trợ variable regex. Nếu có, dùng regex được format theo route variable; nếu không, lọc bằng query để tránh hard-code. Kiểm tra việc giữ lại Time field nếu Table/Time series cần.

**Bước 6 — Drill-down**

Trong Table logs, Data link lấy `trace_id` của **hàng được click**. Mở Tempo trong đúng tenant và khoảng thời gian; không dùng một trace ID hard-code.

**Bước 7 — Regression test**

Thử lựa chọn:

- Một service, một route.
- Hai services, hai routes.
- All services.
- Một route có ký tự `/`, `{` và `}`.
- Time range absolute và relative.
- Chọn series cụ thể trong khi dashboard variable service = All.
- Trường hợp không có dữ liệu.

Kết quả được coi là đúng khi **query, title, description, link và transformation cùng thể hiện một ngữ cảnh**.

---

## 17. Quy trình kiểm tra khi biến không được nội suy

### 17.1. Chuỗi thô vẫn hiện trong title/description

Nếu người dùng thấy `${service:text}` nguyên văn:

1. Biến `service` có thật trên dashboard đó không?
2. Cú pháp có đúng hay bị gõ sai dấu `{ }`?
3. Vị trí text hiện tại có hỗ trợ interpolation hay không?
4. Cách format `:text` được phiên bản đó hỗ trợ không?
5. Panel đang dùng dashboard đúng hay bị nhúng ở nơi không có variable scope?
6. Sau khi đổi biến, panel có refresh/render lại không?

Nếu tính năng chưa hỗ trợ ở vị trí đó, dùng **Text panel/query alias** hoặc mô tả cố định thay vì giả định Grafana sẽ sửa tự động.

### 17.2. Link mở sai dashboard hoặc không mang variables

Kiểm tra:

- Dashboard UID/slug có đúng không?
- Tên tham số `var-service` có trùng tên biến đích không?
- Giá trị value đúng hay chỉ là text hiển thị?
- Multi-select được chuyển thành tham số URL phù hợp chưa?
- URL encoding có giữ đủ route có dấu `&`, `?`?
- Có hai tham số `var-service` cùng tồn tại do dùng `${__all_variables}` và tự thêm một lần nữa không?
- `from/to` hoặc `${__url_time_range}` có được nội suy trong link context không?
- Người dùng có quyền truy cập dashboard đích và data source không?

### 17.3. Data link sai service khi chọn All

Kiểm tra **phần nguồn giá trị**:

- `${service}`: giá trị của dashboard dropdown.
- `${__field.labels.service}`: service của series được click, nếu field còn label đó.
- `${__data.fields["service"]}`: service từ row được click, nếu có field đó.

Không thay cái này bằng cái kia mà không kiểm tra data frames sau transformations.

### 17.4. Transformation không thay đổi sau khi chọn biến

Kiểm tra:

1. Transformation đó có hỗ trợ variable trong **ô nhập cụ thể** hay không?
2. Pattern được điền có phù hợp với field name/data type thực không?
3. Đang dùng `:regex` hay string raw?
4. Khi chọn nhiều values, condition có hiểu thành OR/danh sách không?
5. Tên field có bị alias/transform trước đó đổi không?
6. Phép lọc xảy ra trước hay sau các transformations khác?
7. Panel đang nhận query results mới hay bị No data?

Nếu transformation không hỗ trợ, đưa điều kiện vào query hoặc thiết kế lại data frame; đừng tiếp tục thêm syntax vào một ô vốn chỉ xử lý literal.

---

## 18. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Hành động |
| --- | --- | --- |
| Title hiện literal `${service}` | Không có biến, syntax sai hoặc vị trí không hỗ trợ | Kiểm tra variables và thử title/description thực |
| Title đúng nhưng số liệu sai service | Query thiếu filter biến hoặc selector sai | Mở Query inspector, so labels |
| Chọn All rồi PromQL trả No data | Dùng `=` thay vì `=~` hoặc All value sai | Kiểm tra `:regex` và query đã nội suy |
| Title chỉ hiện một service khi chọn hai | Format/text representation hoặc title hard-code | Thử multi-select và `:text` |
| Link sang dashboard đích mất time range | Không truyền from/to | Bật include range hoặc dùng link built-in phù hợp |
| Link mở sai route | Chỉ truyền dashboard variable thay vì điểm được click | Dùng field label/row data context |
| URL có ký tự `&` khiến giá trị bị cắt | Không encode đúng | Dùng `:percentencode`/`:queryparam` phù hợp |
| Link chứa hai `var-service` khác nhau | Kết hợp `__all_variables` và tham số riêng | Chọn một cách truyền rõ |
| Table vẫn còn mọi services | Transformation không hỗ trợ biến hoặc query không lọc | Kiểm tra output, ưu tiên filter tại source |
| Regex transformation lọc mất trục Time | Pattern chỉ khớp series, không giữ Time field | Kiểm tra kết quả transformation, giữ field cần thiết |
| Data link không có trace ID | Row không có field hoặc transformations xóa field | Inspect Data, giữ đúng field |
| Chuyển region làm legend trùng | Display name không giữ labels | Dùng labels/alias rõ |
| Query Loki quá nặng khi chọn All | All làm match quá nhiều streams | Giới hạn tenant/service, tối ưu selector, số lượng lựa chọn |
| Biến text khác value | Title và query dùng cùng format sai ngữ cảnh | Dùng `:text` cho label, value cho query |
| Link không mở dù URL đúng | Quyền dashboard/datasource đích | Kiểm tra permission và tenant |
| Dashboard clone sang môi trường khác bị rỗng | Tên variables/UIDs/datasource không tương thích | Review provisioning, query và link mapping |

---

## 19. Bài tập tự kiểm tra

### Bài 1 — Title tĩnh

Dashboard có `service` và `environment`; panel đang có title cố định `Checkout errors — prod`. Người dùng có thể chuyển sang staging/payment-api.

**Hỏi:** Viết title template phù hợp và nêu những trường hợp phải thử trước khi publish.

### Bài 2 — Text khác value

Biến `environment` có lựa chọn Text = “Production”, Value = `prod`.

**Hỏi:** Trong panel title nên dùng text hay value? Trong Prometheus label selector cần dùng gì?

### Bài 3 — Multi-select PromQL

Biến `service` chọn hai values `checkout-api` và `payment-api`.

**Hỏi:** Vì sao `service="${service}"` dễ sai? Viết selector phù hợp cho trường hợp multi-select.

### Bài 4 — Missing time range

Data link mở dashboard chi tiết nhưng luôn hiện Last 6h dù dashboard nguồn đang chọn absolute range 10:00–10:30.

**Hỏi:** Cần truyền những thông tin gì? Có hai cách cấu hình nào?

### Bài 5 — Dashboard variable hay field label?

Dashboard variable `service=All`, người dùng click series `payment-api`.

**Hỏi:** Nếu muốn drill-down riêng payment-api, nên truyền `${service}` hay giá trị label/row data của điểm click?

### Bài 6 — URL đặc biệt

Route value là `/api/orders/{id}/confirm?source=mobile`.

**Hỏi:** Tại sao cần URL encoding? Cách dùng format nào có thể phù hợp?

### Bài 7 — Filter fields by name

Query trả fields `Time`, `/checkout`, `/payment`. Variable `route=/checkout`. Transformation regex lọc đúng route nhưng Time series không còn trục X.

**Hỏi:** Có khả năng đã xảy ra gì? Cần kiểm tra và sửa thế nào?

### Bài 8 — Filter data by values

Người học đặt literal `${service}` vào một transformation filter mà phiên bản Grafana đó không hỗ trợ biến trong ô so sánh. Kết quả rỗng.

**Hỏi:** Vì sao không nên tiếp tục thêm regex không được hỗ trợ? Lựa chọn thay thế là gì?

### Bài 9 — Mô tả không nội suy

Panel title có thể hiện `checkout-api` nhưng panel description hiện nguyên `${service:text}`.

**Hỏi:** Có nên coi đó là dữ liệu sai? Cách sửa mô tả như thế nào?

### Bài 10 — Loki và Prometheus

Metric label `route="/checkout"` nhưng log JSON có `request_path="/checkout/19345"`.

**Hỏi:** Truyền biến `route` từ metrics sang Loki có bảo đảm filter đúng không? Vì sao?

### Bài 11 — Trace ID

Một Table logs có cột `trace_id`, một dashboard variable tên `service`.

**Hỏi:** Khi click hàng log, phải lấy trace ID từ đâu để mở trace tương ứng? Cần điều kiện gì để link có ích?

### Bài 12 — Bảo mật

Một dashboard dùng Text box variable `token` chứa một API credential, sau đó thêm `${__all_variables}` vào external link.

**Hỏi:** Rủi ro nào xuất hiện và nên xử lý ra sao?

### Bài 13 — Rename variable

Dashboard đổi tên `environment` thành `env`, queries đã được sửa nhưng panel title và panel link vẫn giữ tên cũ.

**Hỏi:** Quy trình review nên bao gồm những vị trí nào?

### Bài 14 — Top N

Dashboard có biến route, người dùng muốn xem Top 10 routes lỗi cao nhất **trên toàn service**, nhưng query lọc theo route selection trước `topk`.

**Hỏi:** Query hiện đang trả lời câu hỏi nào? Cần đổi thiết kế gì?

### Bài 15 — All và giới hạn tải

Variable `service` hỗ trợ All; khi chọn All, query Loki rất chậm.

**Hỏi:** Có thể làm gì để tối ưu mà không dùng transformation làm rào chắn bảo mật?

### Đáp án tham khảo

1. Có thể dùng `HTTP 5xx — ${environment:text} / ${service:text}`. Thử một, nhiều, All, tên dài và trường hợp No data; xác nhận title và query cùng selection.
2. Title dùng **Text** “Production” để đọc dễ; query PromQL dùng **Value** `prod` trong selector theo đúng formatter.
3. Khi multi-select, nội suy có thể trả nhiều values chứ không phải một chuỗi label. Dùng `service=~"${service:regex}"` và kiểm tra output Query inspector.
4. Truyền **from/to hoặc current time range**, cùng variables cần thiết. Có thể bật chức năng include time range của link editor hoặc dùng biến built-in như `${__url_time_range}` ở link context hỗ trợ.
5. Dùng **field label/row value** của điểm được click; `${service}` là lựa chọn All nên không xác định một series.
6. Các ký tự `/`, `{`, `?`, `=` có thể làm URL bị parse sai khi ghép thẳng. Dùng `:percentencode` hoặc `:queryparam` đúng ngữ cảnh và xem URL preview.
7. Filter có thể loại luôn **Time field** hoặc làm frame không còn dạng Time series. Kiểm tra output transformation, giữ trường thời gian và tên field khớp biến.
8. Ô cấu hình chỉ nhận literal, nên không nội suy biến. Đưa filter vào query/data source hoặc dùng transformation/property thực sự hỗ trợ variables.
9. Đây là vấn đề **tương thích interpolation của vị trí hiển thị**, không nhất thiết là lỗi số liệu. Dùng mô tả tĩnh có nghĩa, Text panel hỗ trợ biến hoặc tính năng tương thích khác.
10. **Không.** Metric dùng route template, log chứa raw path; cần parse/chuẩn hóa route hoặc truy vấn tương ứng. Không giả định hai field có cùng giá trị.
11. Lấy `trace_id` từ **row được click**, nếu có field ấy, rồi mở Tempo có đúng tenant/time range và trace đã được ingest.
12. Credential có thể đi vào URL/browser history/logs và hệ thống đích. Không lưu secrets trong dashboard variables; thu hồi/rotate credential nếu đã lộ và chỉ truyền các biến không nhạy cảm.
13. Audit **queries, chained variables, titles, descriptions, Text panels, dashboard/panel/data links, transformations, provisioning JSON và tests**.
14. Query hiện trả **Top 10 trong các routes được chọn**, không phải trên toàn service. Bỏ route filter ở query ranking hoặc tách selection/hiển thị để giữ Top 10 toàn tập.
15. Hạn chế phạm vi query ở datasource, tối ưu stream selectors, region/tenant, giới hạn multi/All, số series/time range và dùng backend policies. Filtering ở transformation không giảm đầy đủ tải backend và không là cơ chế phân quyền.

---

## 20. Checklist trước khi publish dashboard có nhiều biến

- [ ] Tên biến ổn định, không trùng hoặc mơ hồ giữa các dashboards.
- [ ] Đã phân biệt **value** với **text** của biến.
- [ ] Các lựa chọn **single/multi/All** được kiểm thử riêng.
- [ ] Query PromQL/LogQL/SQL dùng **format theo ngữ cảnh** như `:regex`, `:sqlstring` khi thích hợp.
- [ ] Title phản ánh đúng service/environment/region đang chọn.
- [ ] Description nêu định nghĩa, đơn vị và phạm vi; chỉ dùng interpolation ở nơi thực sự hỗ trợ.
- [ ] Panel title và Display name giữ ngữ nghĩa/identity, không làm legend trùng tên.
- [ ] Dashboard links và panel links giữ variables cùng time range cần thiết.
- [ ] Data links lấy **đúng point/row/field context** khi người dùng click.
- [ ] URL được encode đúng; không truyền trùng `var-name` hoặc nhầm text với value.
- [ ] Không truyền secrets/PII qua variables hoặc external links.
- [ ] Với transformations, đã xác nhận **đúng property hỗ trợ biến** và kiểm tra output sau mỗi bước.
- [ ] Không dùng transformations để thay thế backend filtering khi dữ liệu lớn.
- [ ] Không dùng biến để thay thế phân quyền tenant/data source.
- [ ] Khi đổi variable hoặc query alias, đã audit cả titles, links, transformations.
- [ ] Query inspector và Inspect → Data được sử dụng để xác minh nội suy thực.
- [ ] Time range absolute và relative đều được thử.
- [ ] Có đường đi từ metrics sang Loki logs và Tempo traces nếu correlation được instrument.
- [ ] Dashboard được test ở staging/prod với data source UID và quyền phù hợp.
- [ ] JSON provisioning và URLs được version-control/review theo quy trình nhóm.

## 21. Tổng kết và tài liệu đọc thêm

**Dashboard variables không chỉ để thay giá trị trong query.** Khi sử dụng đúng nơi và đúng định dạng, biến giúp tiêu đề/mô tả phản ánh phạm vi đang xem, links giữ service/environment/time range và những transformations hỗ trợ biến có thể chọn fields/rows động. Tuy nhiên, **giá trị dashboard đang chọn** khác với **giá trị của một điểm hoặc hàng được click**: đây là khác biệt quan trọng nhất khi thiết kế data links có khả năng điều tra thực sự.

Để tránh dashboard “trông đúng nhưng truyền sai ngữ cảnh”, hãy đi theo đường kiểm tra: **variable selection → query đã nội suy → data frames → transformation output → title/description → link preview → dashboard đích**. Nếu một thành phần không hỗ trợ biến, dùng phương án được hỗ trợ và kiểm tra trực tiếp trên phiên bản Grafana đang triển khai; đừng dựa vào giả định mọi ô văn bản đều nội suy giống nhau.

Tài liệu chính thức để tra cứu theo phiên bản Grafana:

- [Grafana — Variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Variable syntax and advanced formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/)
- [Grafana — Add and manage variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/)
- [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Configure dashboard links](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-dashboard-links/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Text visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/text/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
