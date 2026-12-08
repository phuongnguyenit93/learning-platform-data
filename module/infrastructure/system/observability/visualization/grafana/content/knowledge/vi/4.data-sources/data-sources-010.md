# Kiểm tra hỗ trợ plugin, phiên bản và tính năng truy vấn

Trong Grafana, nhìn thấy một loại nguồn dữ liệu trong danh sách cấu hình mới chỉ là điểm bắt đầu. Để đưa nguồn dữ liệu vào dashboard vận hành, cần xác minh **plugin có sẵn và được phép dùng**, **phiên bản các thành phần tương thích** và **các thao tác truy vấn cần thiết thực sự hoạt động**. Một data source có thể kết nối thành công nhưng chưa hỗ trợ truy vấn mong muốn, hoặc một query chạy được trong Explore nhưng không đáp ứng yêu cầu alerting và provisioning.

Bài thuộc chương **Nguồn dữ liệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Phạm vi thực hành là thiết kế dashboard Grafana để truy vấn, trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning khi phân tích sự cố hệ thống. Bài học này hướng dẫn cách **kiểm tra hỗ trợ trước khi thiết kế dashboard**, tránh phát hiện giới hạn kỹ thuật ở bước cuối.

Sau bài này, bạn có thể:

- Phân biệt *plugin*, *data source instance*, *backend lưu trữ* và *tính năng của Grafana*.
- Lập một bảng tương thích giữa phiên bản Grafana, phiên bản plugin, API của backend và môi trường triển khai.
- Kiểm chứng riêng từng chức năng: kết nối, truy vấn trong Explore, hiển thị panel, variables, transformations, tương quan logs/traces và alerting.
- Phân tích lỗi do plugin thiếu, quyền truy cập, kết nối mạng, phiên bản, cú pháp query hoặc dữ liệu rỗng.
- Ghi lại kết quả kiểm tra để nhóm khác có thể tái hiện và quyết định có đưa data source vào sử dụng hay không.

## 1. Phân biệt bốn lớp cấu thành một nguồn dữ liệu Grafana

**Data source plugin** là phần tích hợp giúp Grafana giao tiếp với một kiểu nguồn dữ liệu. Nó có thể cung cấp trình chỉnh sửa truy vấn, cách chuyển kết quả thành data frames, giao diện cấu hình hoặc thành phần backend. Một số plugin được cung cấp cùng Grafana; các plugin khác cần được cài đặt và được quản trị viên cho phép.

**Data source instance** là một cấu hình cụ thể của plugin, ví dụ `Prometheus-Lab` trỏ tới `http://prometheus:9090`. Cùng một plugin Prometheus có thể được cấu hình thành hai instance `Prometheus-Lab` và `Prometheus-Prod`, mỗi instance có UID, endpoint, quyền và cấu hình riêng.

**Backend dữ liệu** là hệ thống thực tế xử lý truy vấn và lưu telemetry: Prometheus, Loki, Tempo, một dịch vụ tương thích API hoặc nền tảng khác. Nó có phiên bản, tập API, khả năng lưu trữ và giới hạn riêng.

**Tính năng của Grafana** là nơi tiêu thụ kết quả truy vấn: Explore, panel/dashboard, variables, transformations, data links, annotations, exemplars, Grafana-managed alerting hoặc các khả năng tương quan tín hiệu. Tính năng này có thể đòi hỏi cả hỗ trợ ở plugin lẫn dữ liệu/backend.

```mermaid
flowchart LR
    U["Người dùng / dashboard / Explore"] --> G["Grafana: giao diện và dịch vụ"]
    G --> P["Data source plugin: Prometheus / Loki / Tempo"]
    P --> I["Data source instance: UID, URL, quyền, xác thực"]
    I --> B["Backend: API, dữ liệu, phiên bản"]
    B --> I
    I --> P
    P --> G
    G --> R["Panels, variables, alerts, liên kết tín hiệu"]
```

Không nên coi các lớp này là một: **cài plugin thành công** không chứng minh endpoint truy cập được; **Save & test thành công** không chứng minh một câu truy vấn cụ thể hợp lệ; **truy vấn có kết quả** không chứng minh plugin hỗ trợ mọi tính năng của Grafana.

### Ví dụ ban đầu

Giả sử nhóm muốn xây dashboard điều tra sự cố checkout:

| Mục đích | Plugin / kiểu nguồn | Backend | Điều tối thiểu cần kiểm chứng |
| --- | --- | --- | --- |
| Metrics và tỷ lệ HTTP 5xx | Prometheus | Prometheus hoặc nguồn tương thích Prometheus API | PromQL, labels, khoảng thời gian, đơn vị và kết quả series |
| Logs theo service/request | Loki | Loki | LogQL, stream labels, log timestamps, quyền đọc logs |
| Traces theo request | Tempo | Tempo | Tra cứu trace ID, TraceQL nếu sử dụng, metadata spans |
| Metrics → trace | Prometheus + Tempo | Metric có exemplar, tracing pipeline | Trace ID, cấu hình liên kết và quyền truy cập cả hai nguồn |
| Logs → trace | Loki + Tempo | Logs có trace ID, trace có dữ liệu | Derived field/internal link hoặc cơ chế tương đương |

Tên plugin và cú pháp trên là trường hợp thường gặp; **khả năng chi tiết phải được xác nhận theo phiên bản đang triển khai**.

## 2. Đừng nhầm giữa “có plugin” và “plugin dùng được”

Khi khảo sát môi trường Grafana, hãy kiểm tra theo thứ tự sau.

### 2.1. Plugin có sẵn trong instance đang truy cập không?

Trong giao diện quản trị hoặc phần quản lý **Plugins/Connections** (tên mục có thể thay đổi theo phiên bản, edition hoặc cấu hình), tìm **plugin ID** và loại plugin. Cần phân biệt:

- **Built-in/core plugin**: được phân phối cùng phiên bản Grafana; không nhất thiết có gói cài đặt độc lập cần nâng cấp.
- **Plugin cài thêm**: được triển khai qua quy trình quản trị plugin và có thể có phiên bản riêng.
- **Plugin trên catalog nhưng chưa khả dụng**: nhìn thấy mô tả trên catalog không có nghĩa plugin đã được cài, được phép kích hoạt hoặc được hỗ trợ trong instance của tổ chức.
- **Plugin khác loại**: panel plugin và app plugin không tự động cung cấp kết nối data source; phải kiểm tra đây có thực sự là **data source plugin**.

Ghi lại **plugin ID** làm khóa định danh. Tên hiển thị có thể tương tự giữa các plugin và thay đổi qua bản phát hành; ID và phiên bản hữu ích hơn khi đối chiếu cấu hình.

Một số triển khai quản lý plugin qua image, file cấu hình hoặc dịch vụ nền tảng; việc một người dùng không thấy nút Install có thể phản ánh quyền hạn/chính sách, không có nghĩa không tồn tại plugin.

### 2.2. Plugin có được phép tải và khởi tạo không?

Đối với plugin cài thêm, cần xác minh chữ ký/trạng thái tin cậy và chính sách cho phép plugin của tổ chức. Grafana áp dụng cơ chế kiểm tra chữ ký cho nhiều loại plugin; chính sách chi tiết và ngoại lệ phụ thuộc bản triển khai. Không tắt xác minh chữ ký hoặc bật plugin chưa được phê duyệt chỉ để hoàn thành bài thực hành.

Một plugin có thể xuất hiện trong danh sách đã cài nhưng lỗi khi khởi tạo do tệp bị thiếu, phiên bản không tương thích, backend component không chạy, hoặc không phù hợp với nền tảng hệ điều hành/kiến trúc. Trong trường hợp có quyền vận hành, xem thông tin trạng thái và log Grafana liên quan; ghi lại lỗi thật thay vì chỉ báo “không hoạt động”.

### 2.3. Đã có data source instance đúng đích chưa?

Vào phần **Data sources/Connections**, chọn instance, ghi lại:

| Thuộc tính | Vì sao phải kiểm tra |
| --- | --- |
| Tên và UID | Tránh dashboard/provisioning trỏ nhầm instance |
| Loại plugin / plugin ID | Biết trình điều khiển truy vấn thực sự |
| Endpoint / URL | Xác định môi trường và đích backend |
| Authentication và TLS | Nhận diện kết nối cần credential/certificate |
| Quyền xem/chỉnh sửa/truy vấn | Giải thích trường hợp thấy dashboard nhưng query thất bại |
| Tùy chọn query, timeout, custom headers | Xác định giới hạn hoặc khác biệt giữa môi trường |
| Cách quản lý: UI hay provisioning | Biết nguồn cấu hình chuẩn để thay đổi |

Không in mật khẩu, token hoặc header nhạy cảm vào tài liệu kiểm thử. Một URL nội bộ hợp lệ **ở máy người học** chưa chắc truy cập được từ tiến trình Grafana chạy trong container/cluster khác.

## 3. Lập ma trận tương thích theo phiên bản

Kết luận “hỗ trợ Grafana” quá chung chung. Phải ghi lại **bộ phiên bản thực tế** và **tính năng cần dùng**:

| Thành phần | Thông tin cần ghi | Rủi ro nếu không kiểm tra |
| --- | --- | --- |
| Grafana | Phiên bản chính xác, edition, tính năng bật/tắt | UI hoặc API cấu hình khác tài liệu |
| Data source plugin | ID, phiên bản/đời phát hành, trạng thái built-in/cài thêm | Plugin không khởi tạo hoặc thiếu tính năng |
| Backend | Sản phẩm, phiên bản và API endpoint | Query operator/API mới chưa được backend hỗ trợ |
| Hạ tầng chạy | OS/kiến trúc, mạng, proxy, chứng chỉ, tenant | Plugin backend chạy lỗi hoặc không kết nối được |
| Quyền / chính sách | Vai trò, folder/data source access, plugin policy | Người trực không truy vấn được dù admin làm được |
| Dữ liệu thực | Metric/label, stream, trace ID, retention và sampling | Query hợp lệ nhưng không có thông tin mong muốn |

### Quy trình xác nhận tính tương thích

1. **Thu thập phiên bản hiện tại.** Đọc phiên bản Grafana từ phần thông tin hệ thống phù hợp với quyền truy cập. Với plugin, ghi ID/phiên bản từ giao diện hoặc trạng thái triển khai. Với backend, dùng thông tin vận hành do nhóm quản trị cung cấp hoặc API thông tin phiên bản được cấp phép truy cập.
2. **Xác định tính năng bắt buộc.** Ví dụ: “bảng p95 và 5xx bằng PromQL”, “tìm logs theo Trace ID”, “tìm trace qua TraceQL”, “Grafana-managed alert rule”, “link exemplar tới Tempo”. Không chỉ ghi “hỗ trợ query”.
3. **Đối chiếu tài liệu phát hành của đúng phiên bản.** Xem yêu cầu Grafana tối thiểu, thay đổi tương thích, tính năng deprecated, yêu cầu backend và edition/license. Dùng nguồn tài liệu của dự án/plugin phù hợp phiên bản triển khai. Không lấy ví dụ từ bản mới hơn làm bằng chứng cho bản cũ.
4. **Kiểm chứng trong instance thật.** Một tính năng được mô tả trong tài liệu vẫn có thể không dùng được do quyền, cấu hình, feature toggle hoặc hạn chế của backend thực tế.
5. **Ghi kết quả và bằng chứng.** Với từng tính năng, lưu bản query, data source UID, khoảng thời gian và kết quả thành công/lỗi, không lưu secret.

Không nên tự áp dụng quy tắc “mọi plugin phiên bản mới nhất đều chạy trên mọi Grafana cũ”. Tương thích phụ thuộc **plugin cụ thể**, yêu cầu được công bố và kết quả kiểm chứng thực tế. Nếu không tìm được thông tin hỗ trợ của một tổ hợp phiên bản, đánh dấu **chưa xác minh**.

### Ma trận quyết định dùng trong dự án

| Tính năng cần dùng | Yêu cầu của nhóm | Bằng chứng tối thiểu | Trạng thái |
| --- | --- | --- | --- |
| Query metrics | PromQL có lọc environment và service | Query trong Explore trả về series đúng nhãn | PASS/FAIL/UNKNOWN |
| Query logs | LogQL trả đúng log trong cửa sổ thời gian | Log thật/giả lập có nguồn rõ ràng và timestamps đúng | PASS/FAIL/UNKNOWN |
| Query traces | Mở trace ID hoặc chạy TraceQL | Trace trả về có service và spans dự kiến | PASS/FAIL/UNKNOWN |
| Dashboard panel | Time series/Table hiển thị đúng dữ liệu | Giá trị và đơn vị khớp với query gốc | PASS/FAIL/UNKNOWN |
| Variables | Danh sách giá trị và filter đúng phạm vi | Chọn service/env thì kết quả thay đổi hợp lý | PASS/FAIL/UNKNOWN |
| Tương quan tín hiệu | Logs/metrics dẫn tới trace | Link mở đúng trace và thời gian | PASS/FAIL/UNKNOWN |
| Alerting | Rule phía server truy vấn/đánh giá được | Chạy preview/evaluation thử theo chính sách lab | PASS/FAIL/UNKNOWN |
| Provisioning | Cấu hình triển khai lại được | UID/endpoint và panel giữ đúng sau tái áp dụng | PASS/FAIL/UNKNOWN |

**UNKNOWN** là trạng thái hợp lệ và quan trọng. Nó có nghĩa tính năng chưa được kiểm tra hoặc không có quyền/bằng chứng để kết luận, khác với **FAIL** khi đã có phép thử phù hợp và quan sát lỗi.

## 4. Kiểm tra truy vấn: bắt đầu từ Explore

**Explore** giúp thử truy vấn và xem dữ liệu nền trước khi thêm vào dashboard. Quy trình cơ bản:

1. Chọn đúng data source instance và xem tên/UID; với nhiều instance cùng loại, đừng mặc định instance được chọn sẵn là đúng môi trường.
2. Chọn time range bao gồm thời điểm dữ liệu được phát sinh. Với dữ liệu thực hành đã được phát lại, kiểm tra timestamp gốc hay timestamp đã được dịch.
3. Chạy một truy vấn đơn giản, ít nhãn, dễ giải thích, rồi mới tăng độ phức tạp.
4. Dùng trình chỉnh sửa theo cú pháp nguồn dữ liệu, quan sát thông báo lỗi và loại kết quả (time series, table, logs, trace).
5. Đối chiếu nhãn, giá trị, đơn vị, timestamp với dữ liệu kỳ vọng; ghi lại chính xác query và phạm vi thời gian.
6. Mở rộng sang dashboard panel, variables và liên kết tín hiệu khi kết quả nền đã tin cậy.

Trình chỉnh sửa trực quan và trình chỉnh sửa mã có thể khác nhau theo plugin/phiên bản. Một plugin có thể có Query Builder nhưng thiếu chức năng của Code mode, hoặc ngược lại. **Câu truy vấn được backend chấp nhận** là bằng chứng tốt hơn việc một toán tử hiện diện trong menu.

### 4.1. Prometheus: xác nhận truy vấn metrics

Nếu Prometheus đang scrape các target, có thể bắt đầu bằng PromQL:

```promql
up
```

Mỗi series `up` thể hiện kết quả scrape cho một target đã biết trong Prometheus: `1` là scrape thành công, `0` là scrape thất bại. Query rỗng có thể là do không có target/phạm vi phù hợp; `up = 1` **không** khẳng định ứng dụng thực hiện nghiệp vụ thành công.

Để lọc target checkout nếu nó tồn tại:

```promql
up{job="checkout"}
```

Giả sử hệ thống có counter `http_requests_total` với labels `service`, `environment` và `code`, bạn có thể kiểm tra tốc độ request:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[5m]
  )
)
```

Đây là **metric minh họa**, không phải tên mặc định bắt buộc. Nếu backend dùng tên metric khác hoặc OpenTelemetry chuyển đổi nhãn theo quy ước khác, phải kiểm tra trước khi áp dụng. Kết quả phải có ý nghĩa trong time range đã chọn và có đủ mẫu để tính `rate()`.

Sau đó kiểm tra biến Grafana trong query Prometheus:

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

Query này yêu cầu dashboard có variables `service`, `environment` và Prometheus data source được plugin hỗ trợ `$__rate_interval`. Cú pháp `:regex` dùng để biểu diễn giá trị variable được chọn dưới dạng regex khi hỗ trợ multi-value/All. Không copy trực tiếp query chứa biến vào một hệ PromQL bên ngoài Grafana rồi coi lỗi cú pháp là lỗi plugin.

**Kết quả cần ghi:** phiên bản backend, data source UID, query nguyên văn, thời gian, labels thực tế, số series/kết quả, đơn vị, trạng thái thành công hoặc thông báo lỗi.

### 4.2. Loki: xác nhận truy vấn logs và LogQL

Một truy vấn log stream minh họa:

```logql
{service_name="checkout", environment="lab"} |= "error"
```

Selector và từ khóa phải khớp **labels thực tế** của Loki; log không bắt buộc có nhãn `service_name` hoặc trường `environment`. Kết quả rỗng không nhất thiết do plugin: có thể không có log chứa từ “error”, nhãn khác hoặc thời gian bị chọn sai.

Nếu nguồn có log JSON và trường `status`, có thể dùng một truy vấn khác:

```logql
{service_name="checkout", environment="lab"}
  | json
  | status >= 500
```

Đảm bảo `status` được parse thành giá trị phù hợp và log thực tế có trường đó. Phép lọc trên nội dung JSON khác với phép lọc nhãn đầu vào; không nên thêm các trường cardinality cao như trace ID làm Loki stream labels để chỉ phục vụ một bài thử.

Khi cần một panel time series về số log lỗi theo thời gian, có thể dùng LogQL metric query:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "error" [5m]
  )
)
```

Số log chứa chuỗi “error” **không tương đương** tỷ lệ HTTP 5xx hoặc số request lỗi thực, trừ khi đã xác minh quy ước ghi log. Plugin và backend phải cùng hỗ trợ loại query mong muốn. Nếu quan sát được logs trong Explore, cần thử thêm metric query và panel trước khi kết luận cả hai kiểu truy vấn đều hỗ trợ.

### 4.3. Tempo: xác nhận truy vấn traces

Tempo và plugin tương ứng thường cho phép mở trace theo **Trace ID**; việc tìm kiếm/Query Builder/TraceQL phụ thuộc phiên bản và cấu hình backend.

Ví dụ TraceQL cho các spans của dịch vụ checkout khi môi trường hỗ trợ:

```traceql
{ resource.service.name = "checkout" }
```

Để kiểm chứng:

1. Nếu đã có Trace ID từ log hoặc quá trình instrument, thử tra cứu **đúng ID** trước.
2. Xác nhận trace chứa spans, thời điểm bắt đầu, duration và tên dịch vụ hợp lý.
3. Thử câu TraceQL đơn giản, xem parser/backend có chấp nhận không.
4. Nếu muốn tìm theo thuộc tính hoặc tình trạng lỗi, kiểm tra attributes và cú pháp được hỗ trợ ở **phiên bản Tempo** thực tế.
5. Xác định việc lấy mẫu (sampling), retention và quyền query; một trace không xuất hiện không tự chứng minh request chưa từng xảy ra.

Khả năng truy xuất một Trace ID đơn lẻ không đủ để khẳng định mọi biểu thức TraceQL hoặc tính năng tìm kiếm nâng cao đều hoạt động.

## 5. Kiểm tra tính năng ngoài truy vấn nền

Truy vấn cơ bản trả kết quả là điều kiện cần nhưng chưa đủ để thiết kế một dashboard điều tra sự cố.

### Panels và kiểu kết quả

Grafana panels tiêu thụ **data frames** do plugin và lớp query cung cấp. Hãy thử ít nhất một panel thực tế:

- **Prometheus → Time series/Stat:** xác nhận series có timestamp và đơn vị đúng; cài unit, field overrides khi cần.
- **Loki → Logs:** kiểm tra trường timestamp, labels, nội dung và cách hiển thị logs. Nếu muốn vẽ đồ thị, thử LogQL metric query tạo series.
- **Tempo → Trace view/Explore:** xác nhận waterfall hiển thị spans; một panel time series thông thường không thể tự vẽ waterfall chỉ nhờ thay loại panel.

Đừng dùng transformations để che lỗi truy vấn hoặc dữ liệu nguồn. Transformations chỉ xử lý dữ liệu Grafana nhận được; chúng không tự thêm một API mà plugin/backend chưa hỗ trợ.

### Variables, query options và multi-value

Kiểm tra liệu data source plugin có cung cấp loại query variable bạn cần hay không. Thử một variable như `service`, xem danh sách giá trị, đổi một giá trị rồi kiểm tra panel phụ thuộc thay đổi đúng.

Đối với Prometheus, lựa chọn “label values” thường hữu ích, nhưng UI query variable và cú pháp có thể thay đổi theo plugin/phiên bản. Nếu bật multi-value hoặc All, kiểm tra cách biến được escape và chèn vào truy vấn. **Không mặc định** lọc bằng dấu `=` có thể nhận nhiều giá trị; ví dụ PromQL dùng regex matcher `=~` khi thích hợp.

Với Loki và Tempo, không giả định tất cả các loại biến có sẵn hoặc cú pháp variable của Prometheus sẽ dùng được nguyên vẹn. Kiểm chứng trực tiếp query variable và panel được biến điều khiển.

### Data links và liên kết metrics, logs, traces

Khả năng xem metrics, logs và traces riêng lẻ **không tự động** tạo liên kết giữa chúng. Những điều cần kiểm tra:

| Luồng mong muốn | Điều kiện cần | Bằng chứng hoàn tất |
| --- | --- | --- |
| Metric → trace (exemplar) | Metric có exemplar gắn trace ID; data source/panel và Tempo được cấu hình phù hợp | Nhấp exemplar mở đúng Trace ID |
| Log → trace | Log chứa Trace ID; Loki derived field/internal link hoặc cơ chế tương đương được cấu hình | Nhấp log mở đúng trace |
| Trace → logs | Traces có ngữ cảnh để tìm logs; Tempo trace-to-logs được cấu hình và ánh xạ nhãn | Mở Explore Loki đúng dịch vụ và time range |
| Trace → metrics | Có mapping service/labels và nguồn metrics phù hợp | Mở metric đúng dịch vụ/phạm vi |
| Panel → dashboard chi tiết | UID dashboard đích, variables và time range được truyền đúng | Drilldown không mất environment/service |

Ví dụ Prometheus dùng `service="checkout"`, Loki dùng `service_name="checkout"`, Tempo dùng `resource.service.name="checkout"`. Chúng biểu diễn cùng một ý niệm nhưng không tự động được ánh xạ. Khi link hỏng, xem mapping labels, query, quyền truy cập và dữ liệu trước khi đổ lỗi cho plugin.

### Grafana-managed alerting

Một query hiển thị được trong Explore **không chứng minh** có thể dùng làm alert rule đánh giá phía server. Grafana-managed alerting cần plugin và đường query đáp ứng các yêu cầu của cơ chế alerting đang chạy; một số nguồn/loại query không tương thích hoặc yêu cầu cấu hình backend cụ thể.

Nếu dự án cần alerting, kiểm tra theo thứ tự:

1. Plugin/data source có hỗ trợ thực thi query trong ngữ cảnh đánh giá alert không?
2. Query trả dữ liệu số phù hợp để evaluation, bao gồm cách giảm series và điều kiện đánh giá?
3. Quyền truy cập, credential, timeout và kết nối của tiến trình đánh giá có hoạt động không?
4. Preview/test rule trong **môi trường lab** cho kết quả giải thích được không?
5. Chính sách “No data” và “Error” đã được đặt theo mục tiêu của cảnh báo chưa?

Tránh dùng log query trả raw log lines như thể đó là series số có thể đánh giá trực tiếp. Khi muốn cảnh báo từ logs, thường cần metric query phù hợp, ví dụ số lần xuất hiện của một mẫu log trong cửa sổ thời gian.

### Provisioning và nâng cấp

Một cấu hình tạo được bằng UI chưa chắc có thể tái áp dụng nguyên vẹn qua provisioning ở môi trường khác. Cần kiểm tra:

- Plugin được cài sẵn trước khi provisioning data source instance.
- `type` trỏ đúng **plugin ID**, `uid` ổn định và không trùng.
- Endpoint và credential được cung cấp đúng theo môi trường; secrets quản lý qua cơ chế phù hợp, không hardcode trong tài liệu.
- Dashboard tham chiếu đúng UID sau khi triển khai; links và variables tiếp tục hoạt động.
- Những thay đổi schema/config của plugin hoặc Grafana được đánh giá trước khi nâng cấp, nhất là phần query editor và plugin-specific settings.

Ví dụ **cấu trúc provisioning tối giản** cho Prometheus trong lab:

```yaml
apiVersion: 1
datasources:
  - name: Prometheus-Lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: false
    editable: false
```

Địa chỉ trên chỉ là ví dụ khi tên DNS `prometheus` thực sự phân giải được từ môi trường chạy Grafana. Nếu backend ở nơi khác, phải thay endpoint. Khi có nhiều tổ chức hoặc tenant, cần điều chỉnh ngữ cảnh cấu hình theo cách triển khai. Việc dùng provisioning không thay thế phép thử query sau khi áp dụng.

## 6. Phân tích lỗi: xác định lớp hỏng trước khi sửa

| Triệu chứng | Khả năng cần kiểm tra | Bước chẩn đoán ưu tiên |
| --- | --- | --- |
| Không tìm thấy plugin trong danh sách | Chưa cài, bị hạn chế bởi edition/chính sách, nhầm loại plugin | Kiểm tra catalog/trạng thái cài đặt và quyền |
| Plugin hiện nhưng không tải được | Phiên bản, chữ ký, backend component, môi trường chạy | Xem thông báo plugin và log Grafana được phép truy cập |
| Data source “Save & test” thất bại | URL, DNS, TLS, proxy, auth, tenant, backend không sẵn sàng | Đọc nguyên văn lỗi, kiểm tra endpoint từ vị trí Grafana |
| Save & test thành công nhưng Explore rỗng | Sai time range, query, nhãn, retention hoặc chưa ingest dữ liệu | Thử query tối giản, xem timestamps/labels |
| Parser báo lỗi khi dùng cú pháp mới | Backend/plugin không hỗ trợ, sai ngôn ngữ query, phiên bản khác tài liệu | Thử cú pháp tối thiểu và đối chiếu tài liệu đúng phiên bản |
| Admin query được nhưng Viewer không được | Quyền data source/tenant, folder hoặc chính sách truy cập | Kiểm tra bằng vai trò người dùng đích |
| Explore có kết quả nhưng panel rỗng | Format dữ liệu, instant/range, override, transformations, time override | So sánh query Inspector với Explore |
| Variable chọn All làm query sai | Chèn nhiều giá trị không đúng matcher/escaping | Xem query sau interpolation, thử một và nhiều giá trị |
| Log có trace ID nhưng không mở được Tempo | Sai regex/field, data source UID, trace đã hết retention, quyền | Kiểm tra ID thật và mở trực tiếp trong Tempo |
| Alert query lỗi dù dashboard chạy | Khả năng query phía server, loại dữ liệu, auth, evaluation context | Thử rule trong lab, xem evaluation error |
| Sau nâng cấp plugin dashboard hiển thị khác | Thay đổi API/query editor/format, schema hoặc mặc định | Đối chiếu release notes, kiểm tra lại các phép thử đại diện |

**Phân biệt ba tình huống phổ biến:**

- **Lỗi kết nối:** Grafana không thể giao tiếp hợp lệ với backend; xem network/auth trước.
- **Lỗi cú pháp hoặc khả năng:** backend hoặc plugin từ chối query; xem ngôn ngữ, phiên bản và tài liệu hỗ trợ.
- **Query hợp lệ nhưng không có dữ liệu:** request chạy thành công và trả rỗng; xem dữ liệu, time range, labels, retention, ingestion và sampling.

“No data” là trạng thái quan sát, không tự đủ bằng chứng để kết luận plugin lỗi hay hệ thống khỏe.

## 7. Quy trình nghiệm thu một data source trước khi dùng chung

Thay vì chỉ đánh dấu “plugin installed”, hãy lập một **phiếu nghiệm thu ngắn** có thể được người khác kiểm chứng.

### Bước A — Khóa thông tin môi trường

Ghi loại hệ thống, phiên bản Grafana, edition, plugin ID/phiên bản, backend/phiên bản, data source UID, môi trường đích và người/nhóm có quyền. Đặt trạng thái `UNKNOWN` nếu chưa xác minh thay vì điền đại.

### Bước B — Chạy bộ truy vấn cơ bản

Trên **đúng data source instance** ở Explore, chạy query tối giản rồi query có lọc service/env theo yêu cầu. Ghi: nguyên văn query, time range, kết quả, lỗi, đơn vị, nhãn liên quan. Nếu không có dữ liệu thực, ghi rõ yêu cầu dữ liệu mẫu hợp lệ để kiểm tra.

### Bước C — Thử tính năng ứng dụng

Tạo một panel đại diện, một variable, một transformation nếu cần và một data link quan trọng. Nếu hệ thống yêu cầu alerting/provisioning, kiểm tra chúng độc lập bằng bài thử được cho phép.

### Bước D — Kiểm tra với vai trò người sử dụng thật

Khả năng được admin xác nhận không bảo đảm người trực vận hành có cùng quyền. Dùng vai trò Viewer/Editor phù hợp hoặc quy trình kiểm thử quyền đã được tổ chức phê duyệt, xác nhận dashboard lẫn backend trả dữ liệu đúng phạm vi.

### Bước E — Ghi kết quả và quyết định

Không dùng một cột PASS duy nhất cho toàn data source. Ghi PASS/FAIL/UNKNOWN cho từng chức năng, bằng chứng đi kèm và hạn chế. Đánh giá trạng thái:

- **Sẵn sàng cho yêu cầu đã xác định:** tất cả tính năng bắt buộc PASS; các giới hạn tùy chọn được ghi rõ.
- **Sẵn sàng có điều kiện:** tính năng cốt lõi PASS nhưng chức năng chưa thiết yếu còn UNKNOWN hoặc có giới hạn đã được chấp nhận.
- **Chưa sẵn sàng:** một tính năng bắt buộc FAIL hoặc chưa có bằng chứng để khẳng định khả năng vận hành.

### Mẫu phiếu nghiệm thu

| Mục | Kết quả cần ghi |
| --- | --- |
| Grafana / edition / phiên bản | … |
| Plugin ID, loại, phiên bản | … |
| Data source UID / môi trường | … |
| Backend, phiên bản, endpoint phi nhạy cảm | … |
| Quyền và cách quản lý cấu hình | … |
| Connectivity test | PASS/FAIL/UNKNOWN + lỗi |
| Explore query | PASS/FAIL/UNKNOWN + query/time range |
| Panel + transformations | PASS/FAIL/UNKNOWN + ảnh/chứng cứ |
| Variables | PASS/FAIL/UNKNOWN + phạm vi thử |
| Correlation / links | PASS/FAIL/UNKNOWN + trace/log mẫu |
| Alerting (nếu bắt buộc) | PASS/FAIL/UNKNOWN + evaluation |
| Provisioning (nếu bắt buộc) | PASS/FAIL/UNKNOWN + UID sau tái áp dụng |
| Ràng buộc, hạn chế, quyết định | … |

## 8. Tình huống mẫu: Tempo có thể tra Trace ID nhưng TraceQL không chạy

Nhóm học viên kết nối thành công một Tempo data source. Trong Explore, nhập Trace ID thì mở được waterfall gồm nhiều spans của `checkout`. Tuy nhiên, query theo `resource.service.name` trả lỗi không hỗ trợ hoặc lỗi cú pháp.

**Điều đã chứng minh:** data source và backend có thể phục vụ truy xuất trace theo ID được thử, với quyền và kết nối đang dùng. **Điều chưa chứng minh:** khả năng tìm kiếm TraceQL trên phiên bản Tempo hiện tại.

Hướng xử lý là ghi lại phiên bản Grafana, plugin, Tempo, query đang thử và lỗi thực tế; đối chiếu cú pháp/khả năng TraceQL của **đúng phiên bản** và kiểm tra yêu cầu cấu hình backend. Không suy đoán một bản nâng cấp chắc chắn giải quyết được vấn đề khi chưa xem compatibility/release notes.

Nếu mục tiêu bài lab chỉ yêu cầu mở trace theo ID từ một log đã có `trace_id`, nhóm có thể tiếp tục phần đó trong phạm vi đã chứng minh, đồng thời đánh dấu **TraceQL search = UNKNOWN/FAIL**. Nếu dashboard sản phẩm yêu cầu tìm trace theo thuộc tính mà không có ID trước, khả năng tìm kiếm là điều kiện bắt buộc và data source **chưa đạt yêu cầu**.

Điểm khác biệt nằm ở **nhu cầu chức năng**, không nằm ở đánh giá chung chung rằng Tempo “chạy” hay “hỏng”.

## 9. Bài thực hành: kiểm tra ba nguồn dữ liệu

### Đề bài

Bạn được giao đánh giá các data source phục vụ dashboard phát hiện lỗi `checkout`: Prometheus cho metrics, Loki cho logs và Tempo cho traces. Môi trường có thể là lab hoặc bản dựng có sẵn; không giả định bạn có quyền cài plugin, sửa secret hay truy cập production.

**Nhiệm vụ:**

1. Lập bảng thông tin cho từng data source: plugin ID, phiên bản, UID, backend, môi trường và quyền truy cập. Với mục chưa biết, ghi rõ UNKNOWN.
2. Trong Explore, chạy **một query tối giản** cho mỗi loại: Prometheus `up`, Loki log selector thực có dữ liệu, Tempo trace theo ID hoặc TraceQL phù hợp. Lưu query, time range, kết quả hoặc lỗi.
3. Tạo hoặc phác thảo một panel metrics của checkout. Xác minh có thể sử dụng đúng nhãn `service` và `environment` hoặc các nhãn tương đương.
4. Tạo một variable lọc service; kiểm tra hai giá trị nếu dữ liệu cho phép. Quan sát query đã được nội suy đúng.
5. Nếu logs chứa Trace ID và Tempo có trace tương ứng, thử link từ log sang trace. Nếu không có ID, ghi rõ dữ liệu/instrumentation cần bổ sung.
6. Nếu bài học có yêu cầu alerting hoặc provisioning, chạy thử ở phạm vi lab và ghi riêng trạng thái; không suy từ Save & test.
7. Hoàn thiện ma trận PASS/FAIL/UNKNOWN và chọn tính năng nào đã đủ điều kiện đưa vào dashboard chung.

### Tiêu chí hoàn thành

Người khác có thể đọc phiếu nghiệm thu và trả lời được: **đang dùng plugin và backend phiên bản nào, query nào đã chạy được, tính năng nào chưa kiểm chứng, có cần nâng cấp/cấu hình/bổ sung dữ liệu hay không, và bằng chứng nằm ở đâu**. Chỉ khi có câu trả lời cụ thể cho các yêu cầu bắt buộc mới nên kết luận “nguồn dữ liệu sẵn sàng”.

### Câu hỏi tự kiểm tra

**1. Data source báo “connected”. Có thể kết luận ngay hỗ trợ alerting không?**  
Không. Cần kiểm tra riêng query phía server, kiểu dữ liệu phù hợp và evaluation theo phiên bản/plugin đang chạy.

**2. Cài plugin phiên bản mới nhất có bảo đảm tương thích Grafana hiện tại không?**  
Không. Cần đối chiếu yêu cầu phiên bản và thực hiện phép thử trên đúng bộ thành phần đang triển khai.

**3. Vì sao Trace ID tra được nhưng TraceQL vẫn có thể lỗi?**  
Hai tính năng dùng khả năng/API khác nhau; hỗ trợ tìm kiếm phụ thuộc plugin, backend, phiên bản và cấu hình. Phải kiểm tra tách biệt.

**4. Explore trả “No data” có đồng nghĩa query không được plugin hỗ trợ?**  
Không. Nếu query hợp lệ nhưng rỗng, hãy xem nhãn, time range, retention, dữ liệu ingest và quyền trước khi kết luận.

**5. Có thể dùng cùng một data source UID ở lab và production không?**  
UID là định danh trong phạm vi Grafana/organization có liên quan. Cùng UID ở hai instance tách biệt có thể giúp tham chiếu dashboard ổn định, nhưng phải kiểm tra endpoint và cấu hình môi trường để tránh trỏ nhầm nguồn. Không tạo UID trùng cho hai data sources trong cùng phạm vi.

## Ghi nhớ

Kiểm tra một nguồn dữ liệu Grafana phải đi qua **plugin khả dụng → bộ phiên bản tương thích → endpoint và quyền truy cập hợp lệ → query thực chạy được → tính năng dashboard cần dùng được xác minh**. Các tín hiệu như plugin hiện trong catalog, Save & test thành công hay một query có kết quả chỉ chứng minh từng phần của chuỗi này. Dùng ma trận PASS/FAIL/UNKNOWN và lưu bằng chứng theo tính năng để xây dashboard truy vấn metrics, logs, traces đáng tin cậy, có khả năng duy trì qua nâng cấp và thay đổi môi trường.
