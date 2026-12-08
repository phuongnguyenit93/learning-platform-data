# Phân biệt dashboard link, panel link và data link

## 1. Bài toán: từ một chỉ số lỗi đến đúng dấu vết sự cố

Trong dashboard tổng quan của hệ thống `checkout`, người trực thấy tỷ lệ HTTP 5xx từ Prometheus tăng trong khoảng 14:00–14:20. Họ cần chuyển từ tổng quan sang dashboard dịch vụ, mở runbook của panel lỗi, nhấp đúng series `checkout` để xem dữ liệu liên quan, rồi từ một hàng log Loki chứa `trace_id` mở đúng trace trong Tempo.

Cả bốn thao tác có thể được gọi chung là điều hướng bằng liên kết. Nhưng Grafana có **dashboard link, panel link và data link**, mỗi loại được kích hoạt ở một cấp khác nhau và mang được những loại ngữ cảnh khác nhau. Chọn sai loại có thể khiến link mở được trang nhưng dẫn đến **sai service, sai khoảng thời gian hoặc sai trace**.

Bài thuộc chương **Liên kết tương tác** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Phạm vi module là thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; kết hợp **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt ba loại liên kết theo vị trí xuất hiện, cấp ngữ cảnh và đối tượng được click.
2. Tạo dashboard link để chuyển giữa các dashboard, giữ time range và dashboard variables.
3. Tạo panel link gắn với tiêu đề panel để mở runbook hoặc dashboard liên quan.
4. Tạo data link lấy nhãn series, timestamp, raw value hoặc giá trị field **cùng hàng**.
5. Dùng các biến link được Grafana hỗ trợ, biết phân biệt raw value và display text.
6. Xây URL có `var-`, `from`, `to` và `time.window` đúng cú pháp, không làm rơi ngữ cảnh.
7. Kiểm tra link từ metrics sang logs và traces, kể cả trường hợp thiếu `trace_id` hoặc không có dữ liệu.
8. Kiểm thử quyền Viewer, an toàn thông tin, lưu và provisioning trước khi phát hành dashboard.

**Nguyên tắc:** Link chỉ đạt yêu cầu khi **đúng trang đích, đúng đối tượng, đúng mốc thời gian, đúng dữ liệu và đúng quyền truy cập**; chỉ mở được URL chưa chứng minh điều tra chính xác.

## 2. Bảng so sánh ba loại liên kết

| Đặc điểm | Dashboard link | Panel link | Data link |
| --- | --- | --- | --- |
| **Cấp cấu hình** | Dashboard | Một panel | Visualization hoặc field của panel |
| **Nơi xuất hiện** | Vùng điều hướng/controls trên dashboard | Biểu tượng/link cạnh tiêu đề panel | Điểm, đường, giá trị, thanh, ô hoặc hàng dữ liệu tùy panel |
| **Cần chọn data point?** | Không | Không | Có hoặc cần tương tác với một giá trị/đối tượng |
| **Ngữ cảnh chính** | Dashboard, variables, time range | Dashboard variables, nội dung chung panel | Series, field, label, value, timestamp hoặc row |
| **Ví dụ** | Overview → Service detail | HTTP 5xx → Runbook | Click payment series → payment detail |
| **Điểm mạnh** | Điều hướng nhất quán giữa dashboards | Tài nguyên gắn với một panel cụ thể | Drilldown chính xác theo dữ liệu được click |
| **Rủi ro** | Không giữ thời gian/biến | Tưởng panel link tự biết điểm hover | Field/label/row không còn sau transformations |

**Quy tắc chọn:**

- Liên kết phục vụ hầu như toàn dashboard → **dashboard link**.
- Liên kết phục vụ cách đọc hoặc xử lý toàn panel → **panel link**.
- Liên kết phải thay đổi tùy **service, instance, timestamp, trace ID được click** → **data link**.

Cả ba đều có thể mở một dashboard hoặc URL bên ngoài. Khác biệt không nằm ở đuôi URL, mà nằm ở **điểm kích hoạt và khả năng lấy ngữ cảnh dữ liệu**.

## 3. Sơ đồ điều hướng trong một quy trình observability

```mermaid
flowchart TD
  A["Dashboard tổng quan<br/>RPS, HTTP 5xx, p95 latency"] -->|"Dashboard link"| B["Dashboard chi tiết<br/>giữ thời gian và variables"]
  A -->|"Panel link ở tiêu đề"| C["Runbook của HTTP 5xx"]
  A -->|"Data link từ series/point"| D["Điều tra service cụ thể"]
  D --> E["Explore Prometheus<br/>xác minh metric"]
  E --> F["Loki<br/>logs cùng service và thời gian"]
  F -->|"Data link từ trace_id"| G["Tempo<br/>trace cụ thể"]
  G --> H["Ghi chú incident<br/>quan sát và giả thuyết"]
```

Prometheus thường lưu metrics tổng hợp theo labels; Loki có logs/stream labels và parsed fields; Tempo lưu traces/spans. **Link không tạo ra nhãn hay trace còn thiếu.** Nếu nguồn không có trace ID, bạn không thể ghép một trace ID chính xác chỉ từ tên service.

## 4. Dashboard link: điều hướng chung cho toàn dashboard

Dashboard link được cấu hình ở mức dashboard và thường nằm trên phần đầu trang hoặc trong controls menu ở những phiên bản hỗ trợ. Nó thích hợp với nhóm dashboards liên quan, chẳng hạn:

- Service overview → Service detail.
- HTTP SLO → Dependency health.
- Regional operations → Cluster diagnostics.
- Production overview → Runbook và tài nguyên liên quan chung.

### 4.1. Hai dạng sử dụng phổ biến

**Liên kết tới dashboards theo tags:** Grafana có thể hiển thị danh sách dashboards mang một hay nhiều tags đã chọn. Hợp lý khi cần menu điều hướng giữa các bảng điều khiển của một nhóm.

**Liên kết dạng URL:** trỏ tới một dashboard UID cụ thể hoặc website bên ngoài được phê duyệt. Hợp lý khi chỉ có một trang đích cần mở.

Các tùy chọn thường được cung cấp trong tài liệu Grafana:

- `Include current time range`: truyền khoảng thời gian nguồn.
- `Include current template variable values`: truyền các giá trị biến hiện được chọn.
- `Open link in new tab`: mở đích trong tab mới.
- `Show as dropdown`: gộp các dashboard links.
- `Show in controls menu`: đưa link vào menu controls trong giao diện hỗ trợ.

### 4.2. Thao tác cấu hình

1. Mở dashboard ở chế độ Edit.
2. Mở Dashboard options/settings → Links, hoặc Add new element → Link nếu giao diện bản đang dùng hỗ trợ.
3. Chọn dạng Dashboards hoặc URL Link.
4. Đặt title rõ ràng và chỉ định tag/URL đích.
5. Bật truyền time range và template variables nếu cần tái hiện cùng ngữ cảnh.
6. Chọn cách hiển thị và tab mới nếu có ích.
7. Save link, Save dashboard, thoát chế độ sửa.
8. Mở link bằng Viewer, kiểm tra đích nhận đúng time range và variables.

Tên menu và vị trí nút có thể khác giữa Grafana versions; thao tác cần dựa vào phiên bản triển khai thật.

### 4.3. Khi dashboard link không đủ

Nếu trong một Time series có ba đường `checkout`, `payment` và `catalog`, dashboard link không tự nhận biết người dùng quan tâm đường nào. Nó có thể truyền variable `service` đã chọn ở dashboard, nhưng **không tự lấy label của điểm/đường được click**.

Nếu muốn link mang service của một đường cụ thể trong Time series, hãy dùng data link.

## 5. Panel link: liên kết gắn với tiêu đề panel

Panel link thường được mở từ biểu tượng/menu link gần **panel title**. Nó dẫn tới runbook, dashboard hoặc site bên ngoài liên quan đến **toàn panel**.

Ví dụ trên panel `Checkout — HTTP 5xx (%)`:

| Panel link | Ý nghĩa |
| --- | --- |
| Runbook — HTTP 5xx | Hướng dẫn phản ứng với tỷ lệ lỗi |
| Định nghĩa SLI | Tài liệu về metric và SLO |
| Dashboard HTTP diagnostics | Mở dashboard chuyên sâu |
| Hướng dẫn PromQL | Giải thích công thức và dữ liệu đầu vào |

### 5.1. Cách cấu hình panel link

1. Mở panel menu → Edit.
2. Tìm **Panel options → Panel links**.
3. Chọn Add link.
4. Đặt Title và URL, có thể sử dụng dashboard template variables.
5. Chọn mở tab mới nếu người trực cần giữ panel gốc.
6. Save thay đổi của panel và dashboard.
7. Kiểm tra biểu tượng/menu panel link khi mở dashboard ở chế độ View.

### 5.2. Panel link có truy cập được giá trị đang hover không?

**Không nên mặc định có.** Một panel link được kích hoạt ở tiêu đề panel, không ở một point, nên không có sự kiện chọn một giá trị như data link.

Nếu dashboard có một variable `service` đang chọn checkout, panel link có thể dùng `$service` để mở trang checkout. Nhưng nếu panel có **nhiều series** và người trực click một đường payment, panel link không được kích hoạt từ đường đó để có ngữ cảnh payment.

Ví dụ panel link dùng biến dashboard:

```text
https://grafana.example/d/service-detail/service-detail?var-service=$service
```

Đó là URL minh họa, không phải UID hợp lệ của hệ thống thật. Với Multi-value hoặc All, cần xử lý định dạng biến đúng.

### 5.3. Panel description không phải panel link

- **Description:** giải thích query, đơn vị, thresholds và giới hạn của phép đo.
- **Panel link:** đưa người xem tới tài liệu/dashboards liên quan.

Một panel có thể có cả hai; đừng dùng link để che thiếu sót của mô tả.

## 6. Data link: liên kết theo đối tượng/giá trị được click

Data link cho phép khai thác **context dữ liệu**, chẳng hạn:

- Nhấp đường payment để mở dashboard payment.
- Nhấp điểm tại 14:05 để điều tra khoảng quanh spike.
- Nhấp hàng Table có `service=checkout` để lọc dashboard.
- Nhấp ô `trace_id` từ Loki để mở trace trong Tempo.
- Nhấp bar trong Bar gauge để mở service tương ứng.

### 6.1. Khả năng tương tác tùy visualization

Theo tài liệu Grafana, Time series thường hiển thị data link khi click đường/điểm; Stat, Gauge và Bar gauge có thể mở menu link khi click vùng visualization; Table thường liên kết theo ô/field. Một số visualization cho phép **One click** để mở nhanh khi chỉ có link phù hợp.

Không có bảo đảm mọi plugin bên thứ ba dùng cùng menu, hỗ trợ cùng variables hay cùng chế độ One click. Phải kiểm thử với loại panel đang dùng.

### 6.2. Tạo data link

1. Mở Edit panel.
2. Tìm **Data links and actions** hoặc phần Data links phù hợp phiên bản.
3. Thêm Add link, nhập Title mô tả rõ đích.
4. Trong URL, gõ ký hiệu `$` để xem các variables được gợi ý.
5. Chọn những biến thực sự tồn tại trong field/data frame của panel.
6. Cân nhắc Open in new tab và One click khi visualization hỗ trợ.
7. Với Table, dùng **field overrides** gắn link đúng cột cần click.
8. Save, rồi thử bằng **hai series/rows khác nhau**.
9. Xem URL đích sau nội suy và kiểm tra query/permissions.

### 6.3. Phân biệt data link với action

Grafana có mục **Data links and actions**. Action có thể gửi API calls theo cấu hình; **không đồng nghĩa** data link điều hướng sang URL. Bài này chỉ hướng dẫn links để quan sát/điều tra, không sử dụng action để thay đổi trạng thái hệ thống production.

## 7. Những biến cần biết khi tạo data link

| Biến | Ý nghĩa | Ví dụ dùng |
| --- | --- | --- |
| `${__series.name}` | Tên series được click | Nhận diện đường trên biểu đồ |
| `${__field.name}` | Tên field kỹ thuật | Liên kết phụ thuộc field |
| `${__field.displayName}` | Tên field hiển thị | Nhãn để người đọc nhận biết |
| `${__field.labels.service}` | Nhãn `service` trên field | Drilldown Prometheus theo service |
| `${__field.labels["service.name"]}` | Nhãn có dấu chấm trong key | Key đặc thù nếu field thật có nhãn đó |
| `${__value.raw}` | Giá trị gốc | Status code, số, ID chưa format |
| `${__value.text}` | Chuỗi đã trình bày | Nội dung hiển thị, không mặc nhiên dùng làm ID |
| `${__value.numeric}` | Giá trị dưới dạng số | Đích cần numeric |
| `${__value.time}` | Timestamp của điểm, Unix epoch milliseconds | Mở khoảng quanh spike |
| `${__value.calc}` | Phép calculation của value nếu có | Phân biệt Last, Max… |
| `${__data.fields["trace_id"]}` | Giá trị field `trace_id` cùng hàng | Loki Table → Tempo |
| `${__data.fields[1]}` | Giá trị field theo vị trí | Không bền nếu đổi thứ tự fields |
| `${__from}` | Bắt đầu khoảng thời gian | Giữ From trong URL |
| `${__to}` | Kết thúc khoảng thời gian | Giữ To trong URL |
| `${__url_time_range}` | Chuỗi tham số time range hiện tại | Ghép đúng `?` và `&` |
| `${__all_variables}` | Tập template variables hiện tại | Chuyển nhiều lựa chọn cùng lúc |

**Chú ý:** Tập biến dùng được phụ thuộc visualization, data frame, field và Grafana version. Biến `__data.fields["trace_id"]` không tự có nếu transformation đã loại field `trace_id`. Biến `__field.labels.service` không tự có nếu PromQL aggregation đã bỏ label service.

### 7.1. Tên field, display name và raw ID

Một Table có field tên `trace_id` nhưng người thiết kế đổi display name thành “Trace”. Khi tạo link, nên dựa trên **raw field** khi cần định danh. Nếu sử dụng display text đã rút thành `4bf92…`, Tempo không nhận được trace ID đầy đủ.

Tương tự, một panel tỷ lệ lỗi có raw `0.025` nhưng hiển thị “2.5%”. Link chuyển `__value.text` cho một API đòi raw fraction có thể sai thang đo. Kiểm tra value gốc và đích cần kiểu nào.

### 7.2. Value timestamp không phải time range dashboard

`__value.time` đại diện thời điểm của điểm có timestamp, còn `__from`/`__to` đại diện khoảng của dashboard. Với một Stat đã Reduce/Max, không thể luôn suy timestamp của đỉnh từ con số Max đã hiển thị nếu dữ liệu time bị loại bỏ.

## 8. Biến dashboard qua URL: `var-` và tên biến thực

Grafana dùng query parameters có tiền tố `var-` để gán giá trị variables của dashboard đích:

```text
https://grafana.example/d/service-detail/service-detail?var-service=checkout&var-environment=prod
```

Đây là URL lab giả định; UID, slug, domain và data source thực phải thay bằng giá trị đã được kiểm tra.

### 8.1. Tên variable khác label hiển thị

Nếu variable có:

```text
Name: environment
Label: Môi trường
```

thì URL phải dùng `var-environment`. Không dùng label “Môi trường” trong URL để mong Grafana tự ánh xạ.

Nếu dashboard nguồn dùng `service` nhưng đích dùng `app`, cần ánh xạ rõ:

```text
/d/service-detail/service-detail?var-app=${__field.labels.service}
```

### 8.2. Truyền nhiều giá trị

Một variable Multi-value có thể xuất hiện như:

```text
?var-service=checkout&var-service=payment
```

Trong data link, template variable có định dạng `:queryparam`:

```text
${var-service:queryparam}
```

Khi kết hợp nhiều variables, phải thêm dấu `&` rõ ràng giữa các biểu thức:

```text
/d/service-detail/service-detail?${var-service:queryparam}&${var-environment:queryparam}
```

Định dạng All có thể được truyền như `var-service=All`. Hãy kiểm tra ý nghĩa All ở dashboard đích, không giả định hai dashboard có cùng phạm vi nguồn hay cùng danh sách dịch vụ.

### 8.3. Truyền toàn bộ variables và một biến cụ thể

`${__all_variables}` có thể truyền bộ lựa chọn hiện tại; tuy nhiên nếu URL cũng thêm `var-service=checkout` thì có thể xuất hiện **hai tham số var-service**.

Tài liệu Grafana hướng dẫn với **panel-to-panel filtering**, đặt Include all variables trước variable cần đặt rõ. Khi triển khai cần kiểm tra URL/giá trị thực được áp, không chỉ dựa vào thứ tự tham số để suy luận.

## 9. Time range là một phần không thể thiếu của link điều tra

### 9.1. `from` và `to`

Grafana hỗ trợ `from` và `to` để đặt giới hạn thời gian trong dashboard URL. Khi chia sẻ một sự cố lịch sử, nên truyền một **khoảng tuyệt đối đã kiểm chứng** thay vì luôn dùng Last 15 minutes.

Ví dụ một URL có from/to dạng epoch milliseconds:

```text
/d/service-detail/service-detail?var-service=checkout&from=1796713200000&to=1796714400000
```

Các con số chỉ minh họa cách truyền thời gian, không gán mốc giờ chưa được kiểm chứng. Trong incident note cần ghi ngày và timezone rõ.

### 9.2. Time range từ dashboard

Một data link có thể ghi:

```text
/d/service-detail/service-detail?var-service=${__field.labels.service}&from=${__from}&to=${__to}
```

URL đã có `?` ở trước; các tham số tiếp theo phân cách bằng `&`.

`__url_time_range` có thể tạo chuỗi dạng `?from=now-6h&to=now`. Nếu URL đã có dấu `?`, không được nối thêm `?` thứ hai. Khi cần chủ động, dùng `&from=${__from}&to=${__to}`.

### 9.3. Mười phút quanh đúng một điểm

Nếu người trực chọn một spike trên Time series, có thể cần khoảng **10 phút quanh điểm** chứ không phải toàn bộ 24 giờ đang xem:

```text
/d/service-detail/service-detail?time=${__value.time}&time.window=600000
```

`600000` milliseconds = 10 phút, tương đương cửa sổ khoảng ±5 phút quanh timestamp. Chỉ dùng khi visualization và data point có cung cấp `__value.time`.

### 9.4. Time override/time shift

Một panel có thể có **Relative time** hoặc **Time shift** khác time picker dashboard. `__url_time_range` được mô tả theo **dashboard time range**, không thể luôn coi là khoảng dữ liệu hiệu lực của panel.

Khi một panel xem dữ liệu “một tuần trước”, link sang dashboard khác phải được thử cụ thể: time picker nguồn, effective range của panel, mốc point được click và time range đích có khớp ý định điều tra không.

## 10. Data link từ Prometheus theo service

Giả sử Prometheus có `http_requests_total` với labels `service`, `environment`. Query Time series:

```promql
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
```

Từ hai đường dữ liệu, tạo data link:

```text
/d/service-detail/service-detail?var-service=${__field.labels.service}&var-environment=${__field.labels.environment}&from=${__from}&to=${__to}
```

**Kiểm thử:**

1. Click checkout, xác minh đích nhận service checkout.
2. Click payment, xác minh đích nhận payment.
3. Đổi time range, xác minh from/to cũng đổi.
4. Đổi label environment nếu có source phù hợp, xác minh không trộn production/staging.
5. Nếu `__field.labels.service` rỗng, kiểm tra query đã `sum by(service,environment)` hay đã loại mất labels.

Không dùng `__series.name` như một khóa nghiệp vụ nếu legend có thể bị đổi thành “Checkout (prod)” hoặc bổ sung text khác.

## 11. Data link từ Loki sang Tempo theo trace ID

Một dòng Loki JSON minh họa:

```json
{
  "timestamp": "2026-12-08T07:05:01Z",
  "service": "checkout",
  "environment": "prod",
  "level": "error",
  "message": "payment upstream timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

LogQL ví dụ:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Nếu Table hiển thị mỗi log event là một row và có field `trace_id`, data link ở cột Trace có thể lấy giá trị cùng hàng:

```text
${__data.fields["trace_id"]}
```

### 11.1. Dùng dashboard trace-detail trung gian

Một URL minh họa tới **dashboard custom do tổ chức tạo**:

```text
/d/trace-detail/trace-detail?var-trace_id=${__data.fields["trace_id"]}&from=${__from}&to=${__to}
```

Dashboard đó phải thực sự tồn tại và có variable `trace_id`/truy vấn Tempo phù hợp. Đây **không phải** URL Explore/Tempo built-in mặc định. Nếu muốn mở trực tiếp Explore, lấy schema/deep link từ đúng phiên bản/plugin và kiểm thử thay vì tự đoán cấu trúc URL `/explore`.

### 11.2. Khi cùng hàng không còn đúng

Nếu Table đã được **Join** sai theo service, một row có thể chứa metric của request khác cùng trace ID, hoặc một transformation **Reduce** đã gộp nhiều logs. Không thể dùng data link để sửa sự thiếu đúng đắn của bảng.

Hãy giữ một hàng = một log event hoặc có khóa tương ứng, đối chiếu raw `trace_id`, source, timestamp trước khi link.

### 11.3. Khi không có trace

Một log thiếu `trace_id` hoặc Tempo không còn trace do retention/sampling/quyền phải được trình bày trung thực. Đừng tạo `var-trace_id=` rỗng rồi coi việc không có trace là nguyên nhân lỗi ứng dụng. Có thể cung cấp đường quay lại Loki/Explore.

## 12. Data link về chính dashboard để lọc các panel khác

Trong Table tổng quan có nhiều rows services, người trực muốn click checkout để biến dashboard `service` đổi thành checkout và các panels khác cũng lọc theo.

Đây là **panel-to-panel filtering bằng data link**, không phải dashboard link chung.

Mẫu URL khái niệm:

```text
/d/service-overview/service-overview?${__all_variables}&var-service=${__data.fields["service"]}&from=${__from}&to=${__to}
```

Các điều kiện:

- Dashboard đích có variable name `service`.
- Table sau transformations còn field `service` đúng hàng.
- Cần bảo toàn thời gian và các variables khác có nghĩa.
- Phải kiểm tra việc trùng `var-service` nếu `__all_variables` đã chứa service.
- Viewer chỉ xem được dữ liệu mà backend cấp quyền, dù họ sửa URL.

Click hai rows khác nhau và xác nhận các panels đích đổi theo đúng rows. Nếu click checkout/payment đều cho kết quả checkout, link có thể đang lấy giá trị cố định thay vì field cùng hàng.

## 13. Dashboard link và panel link cũng có thể truyền variables

Một panel link ở tiêu đề có thể dùng `$service` từ variable dashboard. Một dashboard link có lựa chọn Include current template variable values. Tuy nhiên:

- **Variable chung** chỉ phản ánh lựa chọn trong dashboard.
- **Data link** có thể lấy giá trị một điểm hoặc một row khác với variable chung.
- Với Repeat panels, mỗi bản có thể có scoped variable value; cần thử link từ ít nhất hai bản khác nhau để xem nội suy đúng.
- Nếu đích dùng tên khác, phải ánh xạ rõ. Không tự suy `service` tương đương `app` hoặc `service_name`.

Với nhiều lựa chọn `service`, một panel link có thể truyền tập lựa chọn thay vì một đối tượng cụ thể. Nếu cần click một service, data link theo field label thường rõ hơn.

## 14. URL encoding: dấu câu có thể làm thay đổi ý nghĩa

Giả sử giá trị service thực là `payment&gateway`. Nối trực tiếp:

```text
?var-service=payment&gateway
```

có thể khiến đích chỉ nhận `var-service=payment` và hiểu `gateway` là tham số khác.

Cần dùng cơ chế formatter/encoding phù hợp trong Grafana hoặc kiểm tra URL-encoded value được tạo. Thử các ký tự:

- Dấu cách.
- `&`, `?` và `#`.
- Dấu gạch chéo và dấu bằng.
- Ký tự Unicode trong tên dashboard/field.
- Regex characters `.`, `*`, `+`, `[`, `]` khi biến được dùng trong query.

Không chuyển raw input người dùng vào URL ngoài hoặc tham số truy vấn nhạy cảm mà thiếu escaping/chính sách. `:queryparam` dành cho dashboard template variables là một trợ giúp, nhưng không giải quyết mọi tình huống lấy giá trị động từ row/field.

## 15. URL đến Explore/Tempo không bền vững nếu tự suy schema

Grafana Explore có các query panes, data source UID, queries và time range. URL state của Explore hoặc một deep link plugin có thể thay đổi giữa các phiên bản.

**Đừng tự chế một URL có `/explore` rồi gắn `service=checkout` và cho rằng Grafana tự biết PromQL/LogQL/Tempo query phải chạy.**

Quy trình an toàn:

1. Mở Explore bằng giao diện thực với nguồn cần dùng.
2. Thiết lập query, time range, source/tenant đúng.
3. Dùng chức năng Share/Copy link hoặc tài liệu schema của bản triển khai.
4. Kiểm chứng URL được tạo dùng đúng data source UID và quyền.
5. Nếu có tham số động, thay bằng placeholders đã được Grafana hỗ trợ và thử lại.
6. Kiểm tra sau nâng cấp Grafana/Tempo/Loki plugin.

Đôi khi một **dashboard detail trung gian** với variables công khai sẽ dễ duy trì hơn link thẳng tới Explore có JSON state phức tạp.

## 16. Data link không sửa được ngữ nghĩa một panel

Ba ví dụ cần phân biệt:

**Time series màu đỏ:** có thể chỉ là màu nhận diện service, không chứng minh service bị lỗi. Data link sang Loki phải dùng metric/labels/time, không suy nguyên nhân từ màu.

**Stat Max latency:** panel hiển thị giá trị Max của một khoảng. Nếu đã Reduce và bỏ timestamp, `__value.time` không chắc đại diện chính xác lúc Max xảy ra. Muốn xem spike, nên mở Time series và chọn điểm.

**Table sau Join:** một row có thể bị nhân bản hoặc chứa fields sai hàng nếu khóa ghép không duy nhất. `__data.fields["trace_id"]` sẽ lấy field của row hiện tại, nhưng row đó có thể đã sai ngữ nghĩa. Phải kiểm tra transformations trước.

Link tốt chỉ mang **ngữ cảnh có thật**, không phải bằng chứng nguyên nhân hay công cụ sửa dữ liệu.

## 17. Bảo mật và phân quyền khi điều hướng

Links **không thay thế RBAC, LBAC, phân quyền data source hoặc tenant isolation**. Một viewer thấy link tới Tempo không có nghĩa họ được cấp quyền đọc traces của tenant khác.

### 17.1. Không đưa bí mật vào URL

Tránh truyền:

- Password, token, API key, session cookie.
- Connection string chứa credentials.
- Log payload có PII hoặc dữ liệu khách hàng không được phê duyệt.
- Thông tin bảo mật nội bộ gửi tới domain chưa được phép.

URL có thể được lưu trong browser history, access log, proxy, screenshots hoặc ticket. Chỉ truyền context tối thiểu cần thiết.

### 17.2. Link bên ngoài

Nếu dashboard/panel link trỏ tới runbook, ticketing hoặc website ngoài:

1. Xác minh HTTPS/domain đích được phê duyệt.
2. Cân nhắc nội dung được gửi trong query parameters.
3. Kiểm tra link có yêu cầu SSO và quyền ở đích.
4. Không nhúng credentials để tự động vượt bước đăng nhập.
5. Mở tab mới khi cần giữ dashboard, nhưng tab mới không phải biện pháp bảo mật dữ liệu.

### 17.3. Default variable không phải quyền

`var-environment=prod` chỉ là tham số UI. Người dùng có thể đổi URL; backend vẫn phải ngăn truy vấn không được phép. Không dùng việc ẩn dropdown hoặc chỉ truyền prod làm policy.

## 18. Link và provisioning: cấu hình phải sống qua redeploy

| Loại link | Thường gắn trong | Cần kiểm tra khi import/provision |
| --- | --- | --- |
| Dashboard link | Dashboard settings/controls | Tags, URL, time/variable options |
| Panel link | Panel options | Title, URL, template variables |
| Data link | Panel field config/overrides | Field matcher, placeholders, dữ liệu cùng hàng |
| Plugin deep link | Data source/plugin config | Plugin version, UID, quyền và schema |

Nếu dashboard được quản lý bằng **Git/provisioning**, thay đổi link trong UI có thể bị ghi đè nếu không cập nhật nguồn cấu hình. Dashboard JSON import vào môi trường khác cũng có thể giữ URL absolute trỏ tới Grafana cũ.

Quy trình:

1. Lập inventory các dashboard UIDs và links quan trọng.
2. Kiểm thử trên staging, dùng labels/fields thật.
3. Cập nhật cấu hình nguồn có quản lý phiên bản.
4. Save/redeploy đúng quy trình.
5. Mở lại bằng Viewer, kiểm tra hai services/traces khác nhau.
6. Sau Grafana upgrade hoặc đổi datasource UID, chạy regression links.

Không chỉ chụp ảnh link mở được: cần ghi URL sau nội suy và bối cảnh đích.

## 19. Thực hành A: Dashboard link từ Overview sang Detail

**Mục tiêu:** điều hướng ở cấp toàn dashboard, giữ time range và `environment`.

**Giả định:** Có hai dashboards hợp lệ, Overview và Service detail, cùng khai báo variable `environment`.

### Bước 1 — Chọn dữ liệu thử

Trên Overview chọn `environment=prod`, time range tuyệt đối một giai đoạn có dữ liệu; ghi timezone.

### Bước 2 — Cấu hình dashboard link

Vào dashboard settings/Links hoặc Add new element/Link tùy phiên bản. Trỏ tới Service detail; bật Include current time range và Include current template variable values nếu hỗ trợ. Save.

### Bước 3 — Xác minh

- Click và kiểm tra `environment=prod` ở đích.
- Kiểm tra from/to đúng giai đoạn đã chọn.
- Đổi environment, click lại để biết variable không hardcode.
- Thử ở quyền Viewer.
- Nếu đích dùng biến `env` thay `environment`, sửa ánh xạ cho phù hợp.

**Tiêu chí đạt:** người học giải thích dashboard link không cần điểm dữ liệu và chuyển được context chung một cách có kiểm chứng.

## 20. Thực hành B: Panel link tới runbook HTTP 5xx

**Mục tiêu:** thêm một liên kết tài liệu không phụ thuộc series/point.

### Bước 1 — Tạo panel metric

Nếu có counter `http_requests_total` và labels phù hợp, PromQL tham khảo:

```promql
100 *
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Unit Percent (0–100); kiểm tra denominator và No data. Metric/labels là ví dụ, không có sẵn trên mọi Prometheus.

### Bước 2 — Thêm link

Panel options → Panel links → Add link. Đặt Title **Runbook — HTTP 5xx**, trỏ tới tài liệu nội bộ được phép, chọn mở tab mới nếu hữu ích. Save/reload.

### Bước 3 — Đánh giá

Thử link khi panel đang có nhiều điểm hoặc time range thay đổi; nội dung runbook vẫn là tài nguyên gắn với panel chứ không gắn một điểm riêng. Ghi vì sao không dùng data link cho chức năng này.

**Tiêu chí đạt:** nhận biết link nằm ở title/menu panel và không tự nhận value của điểm hover.

## 21. Thực hành C: Data link từ hai đường Time series

**Mục tiêu:** từ một panel có checkout và payment, click hai đường mở hai phạm vi service khác nhau.

### Bước 1 — Giữ labels

```promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[5m]
  )
)
```

Xác minh hai series có labels mong muốn trong Explore. Nếu lab không có các metric này, dùng nguồn thực có hai series và nhãn tương đương.

### Bước 2 — Tạo data link

```text
/d/service-detail/service-detail?var-service=${__field.labels.service}&var-environment=${__field.labels.environment}&from=${__from}&to=${__to}
```

Dùng dashboard UID/slug thật; đích phải có variables phù hợp.

### Bước 3 — Kiểm tra

1. Click checkout, ghi URL và dữ liệu đích.
2. Click payment, kiểm tra `var-service` khác checkout.
3. Đổi thời gian, xác nhận from/to thay đổi.
4. Nếu muốn mở khoảng quanh point, thử `__value.time` và `time.window` khi hỗ trợ.
5. Thử query đã `sum(...)` bỏ label service, ghi nhận vì sao link không còn chính xác.

**Tiêu chí đạt:** dữ liệu được click quyết định service, không phải một URL cố định.

## 22. Thực hành D: Table Loki và Tempo trace ID

**Mục tiêu:** link theo raw trace ID của đúng một log row.

### Bước 1 — Dữ liệu và bảng

Dùng Loki log JSON có `trace_id` thực. Query ví dụ:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Đưa các fields Time, Service, Message, trace_id vào Table; giữ **một row = một log event**. Nếu lab không có Tempo, dùng hai bản ghi giả lập để test URL và ghi N/A cho xác minh trace thực.

### Bước 2 — Tạo link ở field trace_id

```text
/d/trace-detail/trace-detail?var-trace_id=${__data.fields["trace_id"]}&from=${__from}&to=${__to}
```

Dashboard trace-detail ở đây là dashboard riêng **do người học tạo** và cần có variable/truy vấn Tempo phù hợp, không phải endpoint mặc định.

### Bước 3 — Kiểm chứng

- Click hai rows với trace IDs khác nhau, kiểm tra URL không trùng ID.
- So raw trace ID với JSON log gốc trong Explore.
- Nếu có Tempo, đối chiếu trace/service/time và quyền.
- Thử row thiếu ID, không tạo kết luận trace “không tồn tại” chỉ từ một URL rỗng.

**Tiêu chí đạt:** link lấy đúng field của row, không rút gọn ID và giữ được thời gian điều tra.

## 23. Thực hành E: Click Table để lọc chính dashboard

**Mục tiêu:** thay biến `service` bằng giá trị row được click trong khi giữ environment/time.

Ví dụ Table có hai rows:

| service | rps |
| --- | ---: |
| checkout | 120 |
| payment | 80 |

Tạo data link về cùng dashboard:

```text
/d/service-overview/service-overview?${__all_variables}&var-service=${__data.fields["service"]}&from=${__from}&to=${__to}
```

Trước khi thử, kiểm tra việc `__all_variables` có tạo `var-service` trùng. Nếu có, điều chỉnh theo cơ chế của Grafana version hoặc chỉ truyền các biến cần thiết.

Click hai rows, kiểm tra variable `service`/dữ liệu các panel khác đổi tương ứng. Nếu đích vẫn là All hoặc payment khi click checkout, xem lại tên biến, URL và row context.

## 24. Xử lý sự cố phổ biến

| Lỗi | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Dashboard link mở đúng trang nhưng sai time range | Chưa bật Include current time range | Xem from/to thực tại đích |
| Link từ điểm trong Time series luôn mở cùng service | Dùng giá trị hardcode hoặc biến chung | Dùng field label/series context |
| Panel link không biết điểm đang hover | Không có data point context | Đổi sang data link khi cần |
| Link hiển thị ký tự chưa nội suy | Sai tên biến hoặc field không có dữ liệu | Dùng gợi ý trong editor, inspect frames |
| Table click hai rows mở cùng trace | Dùng ID cố định hoặc field sai | Kiểm tra `__data.fields["trace_id"]` |
| Trace ID ở URL bị ngắn | Dùng formatted value/ellipsis | Dùng raw ID đầy đủ |
| Link tới Tempo mở 404 | UID/schema URL sai hoặc trace hết retention | Kiểm tra đích, nguồn, quyền, time |
| URL có hai dấu `?` | Nối `__url_time_range` sai | Dùng `&` hoặc from/to rõ |
| Data link từ Stat Max không mở mốc đỉnh | Reduction mất timestamp | Chọn điểm trong Time series hoặc truy vấn giữ time |
| Service chứa dấu `&` làm URL sai | Không URL-encode | Kiểm tra formatter và link đã render |
| URL truyền `var-env` nhưng dashboard có `environment` | Sai variable name | Ánh xạ đúng name, không dùng Label |
| Viewer nhận 403 | Quyền đích khác nguồn | Xác minh RBAC/data source/tenant |
| Link sau import trỏ instance cũ | URL absolute hoặc UID khác | Quản lý cấu hình theo môi trường |
| Sau redeploy link biến mất | Provisioning ghi đè UI | Cập nhật dashboard source |
| Đích có No data dù link đúng | Khác retention/labels hoặc nguồn lỗi | Kiểm chứng Explore và time range |
| Panel lặp click checkout nhưng mở payment | Scoped variable không được dùng đúng | Thử từ hai bản repeat |
| Đường HTTP 5xx đỏ dẫn đến sai kết luận | Màu threshold không phải bằng chứng nguyên nhân | Dùng raw query/log/trace để kiểm chứng |
| Table sau Join link tới trace sai row | Join key không duy nhất | Kiểm tra row grain và transformations |
| One click mở ngay không hiện menu | Visualization/chế độ data link | Xem số links và One click config |
| Link theo tag không thấy dashboard mới | Tag không phù hợp | Kiểm tra tags và folder/permission |

## 25. Checklist trước khi đưa links vào production

1. **Phạm vi:** chọn đúng dashboard link, panel link hay data link?
2. **Đích:** URL/UID có thật, ổn định và thuộc môi trường phù hợp?
3. **Nguồn:** data source UID và tenant có đúng?
4. **Ngữ cảnh:** lấy service từ dashboard variable, series label hay Table row?
5. **Fields:** transformations còn giữ raw ID, labels và timestamp cần thiết?
6. **Thời gian:** dùng from/to dashboard hay thời gian của point theo mục tiêu?
7. **Time shift:** panel override có làm link sai mốc lịch sử không?
8. **Variables:** dùng name thật, không dùng label hiển thị?
9. **Multi-value:** định dạng All/nhiều lựa chọn đúng ở đích?
10. **URL syntax:** dấu `?`, `&`, encoding và tham số trùng đã kiểm tra?
11. **Hai đối tượng:** đã thử checkout/payment và hai trace IDs?
12. **Raw value:** ID và numeric value không bị rút gọn/format sai?
13. **No data:** link thất bại có phân biệt source thiếu dữ liệu với sai URL?
14. **Quyền:** Viewer truy cập đúng, không được vượt tenant?
15. **Bảo mật:** URL không truyền token, secret, PII trái chính sách?
16. **Runbook:** link ngoài có owner và còn tồn tại?
17. **Phiên bản:** link được thử trên Grafana/plugin thực tế?
18. **Save/reload:** cấu hình được lưu bền vững?
19. **Provisioning:** cấu hình nguồn đã cập nhật, deploy không ghi đè?
20. **Rollback:** nếu link hỏng, có đường điều tra Explore thủ công?
21. **Tài liệu:** người trực hiểu link dẫn tới gì và sẽ giữ những context nào?

## 26. Câu hỏi tự kiểm tra

**Câu 1.** Link ở đầu dashboard chuyển giữa Overview và Service detail, giữ variables/time range, là loại nào?

*Đáp án:* Dashboard link.

**Câu 2.** Link cạnh tiêu đề panel mở runbook HTTP 5xx, không cần nhấp điểm cụ thể, là loại nào?

*Đáp án:* Panel link.

**Câu 3.** Click đường payment trên Time series phải mở payment detail thay vì checkout. Loại link nào phù hợp?

*Đáp án:* Data link lấy label/series context của đường được click.

**Câu 4.** Trong Table Loki, biến nào lấy trace ID thuộc cùng row?

*Đáp án:* `${__data.fields["trace_id"]}` khi field đó có thật.

**Câu 5.** Vì sao không dùng `__value.text` để truyền trace ID đã hiển thị dạng `4bf92…`?

*Đáp án:* Text đã format có thể bị rút gọn; cần raw ID đầy đủ.

**Câu 6.** Link có `?var-service=checkout?from=...` sai chỗ nào?

*Đáp án:* Chỉ có một dấu `?` mở query; tham số tiếp theo nối bằng `&`.

**Câu 7.** Muốn xem 10 phút quanh điểm 14:05 trong dashboard đang mở 24 giờ, dùng gì?

*Đáp án:* Khi visualization hỗ trợ, `time=${__value.time}&time.window=600000`, thay vì mặc định truyền toàn bộ 24 giờ.

**Câu 8.** Panel link và data link cùng mở một dashboard thì chúng có giống nhau không?

*Đáp án:* Không. Panel link được kích hoạt ở cấp panel; data link có thể phụ thuộc dữ liệu được click.

**Câu 9.** Truyền `var-environment=prod` có chặn viewer sửa URL sang staging không?

*Đáp án:* Không. Quyền phải được cưỡng chế ở Grafana/data source/backend.

**Câu 10.** Một data link mở đúng trace ID nhưng Tempo không còn trace vì retention. Link chắc chắn sai?

*Đáp án:* Chưa chắc. Phải kiểm tra URL, quyền và khả năng lưu/thu thập trace riêng.

## 27. Tài liệu chính thức để đối chiếu version

- [Grafana — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): sự khác biệt ba loại link, tạo dashboard links và panel links, chuyển time/variables.
- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): các visualization hỗ trợ, data link variables, tham số URL và panel-to-panel filtering.
- [Grafana — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/): `var-`, giá trị multi-select, filters, from/to và time.window.
- [Grafana — Dashboard controls](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-controls/): vị trí link/controls ở giao diện mới.
- [Grafana — Configure panel options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): Panel links và các cấu hình panel.

Những URL trong bài dùng domain `grafana.example` hoặc UID giả định, **không phải endpoint có thể mở trực tiếp**. Tên menu, phương pháp tạo URL Explore và các lựa chọn data links cần được thử trên Grafana version/data source plugin đang vận hành.

## 28. Tổng kết

**Dashboard link** phục vụ điều hướng chung của một dashboard; **panel link** gắn với tiêu đề/mục tiêu của một panel; **data link** dùng ngữ cảnh giá trị **series, point, label hoặc row được click** để mở đúng dữ liệu liên quan. Cả ba có thể dẫn tới dashboards hoặc URL khác, nhưng không có cùng khả năng lấy ngữ cảnh.

Đường điều tra Grafana có giá trị khi giữ được **service, environment, nguồn dữ liệu, time range và trace ID chính xác**, đồng thời tôn trọng quyền xem dữ liệu. Links không sửa được instrumentation thiếu, không thay alert rules, không làm dữ liệu No data thành 0 và không tạo trace đã hết retention. Trước khi giao dashboard cho người trực, hãy thử **hai giá trị khác nhau**, xem URL thực, kiểm tra time overrides, quyền Viewer và độ bền qua Save/provisioning.

Một dashboard tốt không chỉ cho người trực nhìn thấy lỗi; nó giúp họ chuyển từ Prometheus metrics sang Loki logs rồi Tempo traces **mà không đánh tráo đối tượng, thời điểm hoặc bằng chứng điều tra**.
