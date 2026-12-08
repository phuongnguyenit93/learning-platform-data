# Giữ điều khiển thời gian cùng bộ lọc dễ nhận biết

## 1. Mục tiêu: người xem phải biết mình đang nhìn dữ liệu nào

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc datasource tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Ở chương **Bố cục linh hoạt**, bài này giải quyết một vấn đề nhỏ về hình thức nhưng rất lớn về độ tin cậy: **người dùng có nhìn thấy và hiểu ngay khoảng thời gian cùng bộ lọc đang áp dụng hay không?**

Hãy tưởng tượng dashboard checkout hiển thị `5xx error rate = 0,2%`. Người trực ca kết luận production đã phục hồi, nhưng thực tế:
- Bộ lọc `environment` vẫn đang là `staging`.
- Time picker đang ở **Yesterday**, không phải **Last 15 minutes**.
- Một panel riêng đặt time override **Last 24 hours**.
- Query của một panel đã cố định `service="catalog"`, mặc dù bộ chọn trên cùng hiển thị `service=checkout`.

Mỗi panel có thể trả dữ liệu hợp lệ; **kết luận chung vẫn sai** vì người xem không biết phạm vi thực. Thiết kế tốt phải trả lời rõ ba câu hỏi ngay tại điểm bắt đầu đọc dashboard:

1. **Khi nào?** Khoảng thời gian, timezone, mức độ cập nhật.
2. **Ở đâu/đối tượng nào?** Environment, cluster, namespace, service, region, route hoặc tenant tùy hệ thống.
3. **Cùng một phạm vi không?** Những panel nào tuân thủ bộ lọc chung; panel nào có ngoại lệ được giải thích?

Sau bài học, bạn có thể bố trí time picker, refresh và dashboard variables dễ nhận diện; thiết kế cascading filters; kiểm chứng filter thực sự tác động đến query; giữ ngữ cảnh khi drilldown; và tránh các sai lầm do giá trị mặc định, bộ lọc ẩn, `All`, multi-select hay panel time override.

> **Lưu ý:** Vị trí thanh điều khiển, loại biến, hành vi URL, tùy chọn refresh và các matcher có thể khác giữa phiên bản Grafana hoặc datasource plugin. Các ví dụ mô tả nguyên tắc cùng các cấu hình phổ biến; kiểm chứng trên bản Grafana bạn đang dùng trước khi áp dụng cho dashboard sản xuất.

## 2. Ba lớp ngữ cảnh mà người xem cần nhìn thấy

Bộ lọc của dashboard không chỉ là một dãy dropdown. Ngữ cảnh phải đủ để người xem diễn giải mọi phép đo:

| Lớp ngữ cảnh | Nội dung | Ví dụ hiển thị | Vì sao quan trọng |
| --- | --- | --- | --- |
| **Thời gian** | From/To, tương đối/tuyệt đối, timezone, refresh | `Last 30 minutes · UTC+7 · Refresh 30s` | Tránh đọc dữ liệu cũ là hiện tại hoặc so mốc sai |
| **Phạm vi thực thể** | Environment, cluster, service, region, route | `prod / payments-cluster / checkout / All routes` | Tránh trộn staging, production và nhiều service |
| **Ngoại lệ và tính đầy đủ** | Panel time override, query lọc cố định, pipeline lag, No data | `Latency uses last 1h`, `Logs ingest 1–2m late` | Tránh tin các panel đang cùng khoảng và cùng tập quan sát |

Người xem thường đi từ tiêu đề dashboard tới variables/time picker, rồi xuống nhóm KPI và Time series đầu tiên. **Giữ ngữ cảnh ở gần các quyết định**: time picker và bộ lọc tổng quan cần nhìn thấy hoặc truy cập dễ dàng; ngoại lệ phải có nhãn tại panel sử dụng ngoại lệ, thay vì bị giấu trong editor.

Một bố cục khởi đầu hợp lý:

```text
CHECKOUT — Production observability
[Environment: prod] [Cluster: payments] [Service: checkout] [Route: All]
                                              [Last 30 minutes] [Refresh: 30s]

TÌNH HÌNH HIỆN TẠI
[5xx rate (%)]  [p95 latency (ms)]  [Requests/s]  [Sample age (s)]

KHOANH VÙNG
[Errors by route]     [Latency by instance/version]

BẰNG CHỨNG
[Explore related logs]     [Open trace details]
```

Đây là **sơ đồ nguyên tắc**, không cam kết mọi phiên bản Grafana đặt controls trên một dòng theo đúng thứ tự pixel. Khi giao diện tự bố trí lại trên màn hình hẹp, hãy giữ **nhãn rõ, đường truy cập ngắn và ngữ cảnh dễ xác nhận**.

## 3. Phân biệt time range, refresh và cửa sổ tính toán

Ba khái niệm này thường cùng xuất hiện trong editor nên rất dễ bị lẫn:

| Điều khiển/cấu hình | Nó quyết định điều gì? | Ví dụ | Nó không có nghĩa là |
| --- | --- | --- | --- |
| **Dashboard time range** | Phạm vi thời gian các panel dùng để query, nếu không có ngoại lệ | `Last 30 minutes` | Cửa sổ `rate()` luôn bằng 30 phút |
| **Auto-refresh** | Khoảng cách giữa những lần dashboard yêu cầu cập nhật dữ liệu khi đang mở | `30s` | Backend có mẫu mới mỗi 30 giây |
| **PromQL range window** | Số mẫu lịch sử dùng để tính một điểm | `rate(http_requests_total[5m])` | Refresh = 5 phút |
| **Query step/interval** | Bước đánh giá/độ phân giải các điểm trong range query | `1m` | Scrape interval chắc chắn 1 phút |
| **Panel time override** | Một panel cố tình dùng khoảng khác dashboard | `Last 24h` cho baseline | Tất cả panel đều hiển thị cùng 24 giờ |
| **Ingestion lag/Now delay** | Độ trễ backend nhận dữ liệu hoặc cửa sổ hiển thị cố ý kết thúc sớm | `now-2m` | Dữ liệu sẽ ingest nhanh hơn vì đổi UI |

Ví dụ dashboard chọn `Last 30 minutes`, đặt `Refresh = 30s` và query Prometheus dùng `rate(...[5m])`. Mỗi lượt refresh có thể yêu cầu chuỗi giá trị trong 30 phút gần nhất, trong đó **mỗi điểm rate** sử dụng cửa sổ 5 phút. Người xem không được gọi đó là “error count trong 30 phút” khi query thực ra trả **requests/giây**.

### 3.1. Relative time và absolute time

- **Relative time** như `Last 15 minutes` hoặc `now-30m to now` phù hợp trực ca vì cửa sổ trượt theo thời điểm hiện tại.
- **Absolute time** như từ `2026-12-08 14:00` đến `2026-12-08 14:30` phù hợp điều tra một incident đã xảy ra và chia sẻ lại bằng chứng. Khi chọn, cần ghi **timezone** để người khác không hiểu nhầm thời điểm.
- Nếu muốn xem **30 phút dữ liệu đã ổn định và kết thúc cách hiện tại 2 phút**, chọn `From: now-32m`, `To: now-2m`. Nếu chỉ đổi To mà giữ `From: now-30m` thì cửa sổ chỉ còn 28 phút.

Không dùng các giá trị thời gian ví dụ này như yêu cầu cố định về độ trễ của hệ thống; chọn mức lùi dựa trên độ mới quan sát được của datasource.

## 4. Đặt time picker và bộ lọc ở nơi dễ nhận biết

### 4.1. Vị trí và trật tự ưu tiên

Ở đầu dashboard, ưu tiên các control quyết định **toàn bộ phạm vi xem**: environment, service và time range. Các bộ lọc chi tiết như route, pod, instance hoặc trace ID nên xuất hiện khi chúng thực sự được dùng, tránh mở dashboard với một hàng dài 15 dropdown khó đọc.

Bố cục gợi ý:

1. **Tiêu đề dashboard** nói rõ đối tượng/điều kiện quan sát, ví dụ `Checkout service · metrics/logs/traces`.
2. **Các biến tác động rộng** như `Environment`, `Cluster`, `Service`, `Region` ở khu vực variables dễ nhìn.
3. **Time picker và auto-refresh** tiếp cận được từ vùng đầu dashboard; đừng giấu thay đổi time range trong một panel không liên quan.
4. **Phần mô tả ngắn** ghi phạm vi khác biệt, giới hạn dữ liệu hoặc liên kết đến runbook.
5. **Panel đầu** phản ánh lựa chọn hiện tại; nếu cố tình không tuân theo global filters, panel phải ghi ngoại lệ.

Không phải mọi tùy chọn của Grafana đều cho phép **kéo thả time picker** đến vị trí bất kỳ. Khi không tùy biến được vị trí native controls, giữ phần ngữ cảnh có thể đọc được bằng **tên biến, tiêu đề và mô tả panel**, chứ không giả định có thể sửa mọi thành phần của giao diện.

### 4.2. Nhãn biến cho người sử dụng, không chỉ cho người viết query

| Tên kỹ thuật khó hiểu | Nhãn gợi ý | Ví dụ giá trị |
| --- | --- | --- |
| `env` | **Environment** | `prod`, `staging` |
| `svc` | **Service** | `checkout`, `catalog` |
| `ns` | **Namespace** | `payments` |
| `loc` | **Serving region** | `ap-southeast-1` |
| `path` | **HTTP route** | `/payment`, `/checkout` |
| `tenant` | **Tenant / Account scope** nếu được phép | Một mã có quyền truy vấn |

Tên biến trong query có thể ngắn (`$env`), nhưng nhãn hiển thị nên giúp người mới hiểu **đang lọc cái gì**. Đừng đặt `Region` khi giá trị thực sự là **cloud region của cluster**, nếu người xem có thể hiểu nhầm đó là vị trí khách hàng.

### 4.3. Không làm bộ lọc “vô hình”

Một biến bị ẩn hoàn toàn khỏi người xem vẫn có thể ảnh hưởng query nếu được sử dụng. Việc này phù hợp với một giá trị kỹ thuật cố định, nhưng **không phù hợp** khi người trực ca cần biết dashboard đang lọc `staging` thay vì `prod`.

Nếu phải dùng biến ẩn:

- Có lý do rõ như mặc định kỹ thuật chỉ phục vụ nội bộ.
- Không che một điều kiện làm thay đổi ý nghĩa SLO hoặc số người dùng bị ảnh hưởng.
- Hiển thị phạm vi kết quả ở **tiêu đề, mô tả hoặc một field** khi cần.
- Kiểm tra quyền người xem và cách biến được truyền khi mở dashboard từ link.

## 5. Thiết kế biến dashboard: loại nào để làm gì?

Grafana có nhiều loại variables; số loại và cách cấu hình tùy phiên bản/datasource. Một số kiểu thường gặp:

| Loại biến | Ví dụ | Lúc nào phù hợp | Cảnh báo |
| --- | --- | --- | --- |
| **Query variable** | Danh sách `service` từ label values/SQL | Danh mục thực thể thay đổi theo dữ liệu | Query lấy danh sách phải đúng datasource, time scope và quyền |
| **Custom variable** | `prod, staging` | Tập giá trị nhỏ, tương đối ổn định | Không tự cập nhật khi hệ thống thêm môi trường |
| **Constant variable** | Một mã khu vực/quy ước query ổn định | Tránh lặp chuỗi kỹ thuật | Không nên ẩn scope quan trọng mà người xem cần biết |
| **Text box variable** | Request ID hoặc chuỗi tìm kiếm do người dùng nhập | Điều tra một đối tượng cụ thể | Validate/escape cú pháp, tránh input làm query quá rộng |
| **Data source variable** | Chọn một datasource tương thích | Dashboard dùng nhiều backend tương đương | Không bảo đảm metrics/labels đồng nhất giữa datasources |
| **Interval variable** | 1m, 5m, 15m | Người dùng cần điều chỉnh bucket/window theo mục đích | Không nhầm interval với time picker hoặc refresh |
| **Ad hoc filters** (khi hỗ trợ) | `cluster=prod-a` | Lọc linh hoạt theo key/value ở datasource hỗ trợ | Không áp tự động cho mọi plugin và không nên giấu khỏi UI |

**Điều quan trọng:** một variable được tạo ra không có nghĩa **mọi query tự dùng nó**. Từng panel phải tham chiếu biến đúng khi cần, hoặc datasource hỗ trợ một cơ chế lọc có ngữ nghĩa rõ. Kết quả đã bị filter tại query thường khác việc chỉ giới hạn những field được hiển thị sau transformations.

## 6. Tổ chức thứ tự biến theo quan hệ phụ thuộc

Một dashboard có thể có các biến:

```text
Environment → Cluster → Namespace → Service → Route
                    ↘ Region (nếu có ý nghĩa riêng)
```

Đây chỉ là ví dụ: trong một kiến trúc, một service có thể chạy trên nhiều clusters, còn route thuộc một service; trong kiến trúc khác, quan hệ không theo chuỗi này. **Thứ tự bộ lọc phải phản ánh mô hình thật** thay vì áp một công thức cứng.

### 6.1. Cascading filters

Nếu `Service` chỉ có ý nghĩa trong `Environment` và `Cluster`, query của biến `service` nên sử dụng các giá trị hiện tại của biến cha khi datasource hỗ trợ. Điều này tránh tình trạng chọn `environment=prod` nhưng dropdown service liệt kê cả các service chỉ tồn tại ở staging.

Một sơ đồ:

```mermaid
flowchart TD
    A["Environment = prod"] --> B["Cluster: các cluster thuộc prod"]
    B --> C["Service: các service trong cluster đã chọn"]
    C --> D["Route: các route thuộc service"]
    D --> E["Query panels với bộ lọc nhất quán"]
    A --> E
    B --> E
    C --> E
```

**Kiểm tra bắt buộc:** thay biến cha `Environment` rồi quan sát biến con có tải lại danh sách và giữ giá trị **còn hợp lệ** hay không. Nếu Service vẫn giữ một giá trị chỉ có ở staging, một số panel có thể trả `No data` mà người xem tưởng production không có traffic.

### 6.2. Cấu hình refresh của biến khác auto-refresh dashboard

Một số query variables cho cấu hình **Refresh** khi dashboard load hoặc khi time range đổi, tùy phiên bản. Điều đó **không có nghĩa** dropdown cập nhật lại đầy đủ mỗi khi dashboard auto-refresh. Nếu danh mục service mới không xuất hiện sau deploy, kiểm tra **lịch cập nhật biến**, query danh sách và datasource; giảm refresh dashboard từ 1m xuống 5s không tự giải quyết mọi trường hợp.

### 6.3. Giá trị không còn hợp lệ

Khi service hoặc route biến mất sau thay đổi:

- Người xem nên có khả năng nhận ra **giá trị đang được chọn**.
- Query list của biến con nên phản ánh các giá trị còn hợp lệ khi phù hợp.
- Một trạng thái **No data** cần được kiểm tra cùng danh sách labels và time range, không tự diễn giải là “0 lỗi”.
- Nếu dashboard deep link chứa một service đã bị xóa, cần có hướng xử lý rõ: chọn lại biến hoặc thông báo phạm vi không còn khả dụng.

## 7. Chọn một, nhiều giá trị và “All”: nghĩa là gì?

Một bộ lọc dễ nhận biết phải cho người xem biết rõ **một giá trị**, **nhiều giá trị** hay **tất cả giá trị trong một phạm vi** đang được dùng.

| Tình huống | Điều người xem dễ hiểu nhầm | Cách làm rõ |
| --- | --- | --- |
| `Service = checkout` | Đúng toàn bộ services | Nhãn/giá trị hiển thị rõ `checkout` |
| `Service = checkout + catalog` | Tưởng chỉ một service | Hiển thị dấu hiệu multi-select và kiểm tra truy vấn |
| `Service = All` | Tưởng tất cả mọi môi trường/tenant | Ghi “All services **trong environment đã chọn**” |
| `Region = All` nhưng panel có `region="ap"` cố định | Tưởng panel đã lọc mọi region | Kiểm tra query và ghi ngoại lệ |
| `Route = All` nhưng biến chỉ truy xuất 100 route đầu | Tưởng bao phủ toàn hệ thống | Xác minh query tạo options và giới hạn |
| Chưa chọn giá trị hoặc giá trị rỗng | Tưởng All | Định nghĩa rõ empty selection và quan sát query sinh ra |

### 7.1. Multi-value và matcher PromQL

Trong Prometheus, một selector dùng **exact match** thường hợp lý khi chỉ có một giá trị:

```promql
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[$__rate_interval])
)
```

Khi biến `$service` hỗ trợ **Multi-value** hoặc **All**, matcher regex thường được dùng:

```promql
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

Cú pháp này **phụ thuộc cách Grafana nội suy biến cho Prometheus**, giá trị đặc biệt All và convention labels. Hãy xem query cuối trong Inspector/Explore. Không chuyển mọi selector thành regex bất kể nghiệp vụ; một `All` quá rộng có thể tạo số series rất lớn hoặc trộn không gian dữ liệu ngoài phạm vi người xem mong muốn.

### 7.2. Custom All value không phải luôn là “mọi dữ liệu”

Một số phiên bản cho định nghĩa **Custom all value**. Nếu bạn đặt `.*` cho matcher regex, nó có thể khớp nhiều label values nhưng không mặc nhiên bảo đảm mọi series, mọi tenant hoặc mọi dữ liệu thiếu nhãn đều được bao phủ. Với SQL, `All` có thể cần một nhánh query riêng hoặc cấu hình interpolation phù hợp, không thể mặc định biến thành một phần tử chuỗi `'All'`.

**Trước khi lưu:** chạy query với các trường hợp **một giá trị, hai giá trị, All và giá trị không hợp lệ**. Xem số series/rows và scope thực tế.

## 8. Một bộ lọc hiển thị chưa chắc đang được query sử dụng

Grafana có thể cho một panel tham chiếu `$service`, còn panel khác cố định `service="catalog"`. Nếu người xem chọn checkout nhưng không biết ngoại lệ, dashboard có thể kết hợp hai hệ thống vào một màn hình.

### 8.1. Ví dụ Prometheus dùng biến

Giả định metric có labels `environment`, `service` và `status`. Dashboard variables là `$environment` và `$service`:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"$environment",
      service=~"$service"
    }[$__rate_interval]
  )
)
```

Panel error rate dùng cùng scope:

```promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[5m])
)
```

**Điều kiện đọc đúng:** numerator/denominator cùng tập label và cửa sổ, traffic tồn tại, các series 5xx được instrument hoặc xử lý no-data đúng. Khi service multi-select, kết quả theo `service` là **tỷ lệ từng service**; không mặc định đó là tỷ lệ chung của toàn bộ services đã chọn. Muốn tỷ lệ tổng, cần **tổng tử / tổng mẫu** trên tập chọn.

### 8.2. Ví dụ Loki dùng cùng ngữ cảnh nhưng labels khác

Nếu Loki sử dụng label `service_name` thay vì `service`:

```logql
{environment=~"$environment", service_name=~"$service"} |= "timeout"
```

Đây là query lọc **các dòng log** có chứa từ `timeout`, không phải phép đo trực tiếp số HTTP responses thất bại. Nếu Loki không có label `environment`, query có thể trả rỗng; cần dựa vào labels thực tế và quy tắc tenant, không giả định Prometheus và Loki dùng cùng label name.

### 8.3. SQL dùng cách nội suy phù hợp với kiểu biến

Ví dụ PostgreSQL giả định có bảng `http_request_events`, cột `event_time`, `environment`, `service`, `status_code`:

```sql
SELECT
  service,
  COUNT(*) AS requests,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) AS errors_5xx
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND environment IN (${environment:sqlstring})
  AND service IN (${service:sqlstring})
GROUP BY service
ORDER BY errors_5xx DESC, service ASC;
```

`${environment:sqlstring}` và `${service:sqlstring}` là **Grafana variable interpolation** minh họa. Cần tạo biến và datasource/plugin cho phép định dạng `sqlstring` tương ứng; kiểm tra xử lý giá trị All, empty selection và cách escape trước khi dùng. Không ghép trực tiếp input tự do của người dùng vào SQL khi không hiểu cách nội suy/escaping, và không coi biến dashboard là ranh giới bảo mật cho tenant.

Trong mọi datasource, **cùng tên biến không bảo đảm cùng cách nội suy**. Kiểm chứng truy vấn đã thực thi, không chỉ xem dropdown phía trên.

## 9. Đồng nhất thời gian giữa các panel mà không che ngoại lệ

Mặc định, nhiều panel trên một dashboard dùng cùng **dashboard time picker**. Tuy nhiên, có những lý do tốt để một panel khác thời gian:

- Panel `24h baseline` để đối chiếu với `Last 15 minutes`.
- Panel `Yesterday same hour` cho chu kỳ theo ngày.
- Panel báo cáo chậm ingest nên **kết thúc tại `now-2m`** thay vì `now`.
- Panel tổng hợp `Top errors in selected 30m`, còn time series hiển thị xu hướng 2 giờ.

### 9.1. Nguyên tắc đặt nhãn cho ngoại lệ

| Panel | Dashboard time picker | Panel time override | Tiêu đề rõ hơn |
| --- | --- | --- | --- |
| 5xx rate live | Last 30m | Không | `Checkout 5xx rate (%) — last 30m` |
| Historical baseline | Last 30m | Relative 24h | `Checkout 5xx baseline — last 24h` |
| Top routes | Last 30m | Không; query count trong phạm vi được chọn | `Top routes by 5xx count — selected range` |
| Completed data view | Last 30m | Kết thúc cố ý trễ nếu được cấu hình | `Error count — data through T−2m` |

Đừng cố đồng bộ mọi panel một cách mù quáng; thay vào đó **để người xem biết rõ panel nào khác phạm vi và vì sao**. Nếu title chỉ ghi `Last 30m` nhưng panel thực dùng time override 24 giờ, title tạo bằng chứng sai.

### 9.2. Time series so sánh cần cùng trục thời gian

Khi xem lỗi, latency và traffic cùng một hàng, hãy xác nhận:
- Time range của chúng bằng nhau nếu mục tiêu là tương quan từng thời điểm.
- Timezone đồng nhất; timestamp của logs/traces có thể được gửi dạng UTC nhưng hiển thị theo timezone người xem.
- Step/query windows hợp lý: `rate(...[5m])` so với `rate(...[30m])` có mức làm mượt khác nhau dù cùng range.
- Không biến No data thành zero chỉ để đường trông liên tục.

Trong Grafana, các thành phần như dashboard time picker, panel query options và time override có quan hệ nhưng không phải một công tắc duy nhất. **Inspect → Query** và **Explore** giúp xác minh phạm vi thực.

## 10. Timezone: 14:10 của ai?

Sự cố xảy ra lúc **14:10** theo giờ Việt Nam có thể được ghi trong nguồn telemetry bằng **UTC**. Người dùng ở múi giờ khác hoặc dashboard chọn chế độ UTC có thể thấy một mốc giờ khác trên trục X mà **vẫn là cùng sự kiện**.

Để tránh so sai:

1. Xác định dashboard đang hiển thị theo **Browser local time**, **UTC** hay timezone được chọn trong thiết lập mà phiên bản hỗ trợ.
2. Khi chia sẻ một **absolute time range**, ghi rõ timezone: ví dụ `2026-12-08 14:00–14:30 Asia/Ho_Chi_Minh`.
3. Giữ liên kết sang Explore, logs/traces dựa trên **khoảng thời gian tương ứng cùng sự kiện**, tránh copy chuỗi giờ địa phương mà thiếu timezone.
4. Kiểm tra **clock skew** ở ứng dụng/collector nếu logs và traces lệch hàng phút bất thường; đổi timezone không sửa sai thời gian đo.
5. Nếu phải báo cáo với nhiều nhóm ở các múi giờ khác nhau, dùng timestamp ISO 8601 có offset hoặc UTC trong ticket, ngoài việc cung cấp screenshot dashboard.

Không nên coi timezone là một bộ lọc metric: nó chủ yếu ảnh hưởng **cách diễn giải thời điểm**; tùy query macro, nhóm theo ngày/giờ địa phương cũng có thể phụ thuộc timezone và cần xác minh khi làm báo cáo theo ca/ngày.

## 11. Refresh và độ mới thực tế: control phải nói đúng điều nó làm

Nếu Prometheus scrape mỗi 30 giây và số liệu qua pipeline remote-write mất thêm 60 giây mới truy vấn được, đặt dashboard refresh 5 giây có thể tạo nhiều lượt query lặp mà chưa có mẫu mới. Với Loki/Tempo, log/trace search còn phụ thuộc batching, sampling, indexing và retention.

Một mô hình gần đúng:

```text
Độ trễ người dùng nhìn thấy sự kiện
  ≈ Độ trễ sinh dữ liệu / scrape / ingest
  + Chờ lượt dashboard refresh tiếp theo
  + Thời gian query và render
```

Control `Refresh = 30s` là **lịch cập nhật UI khi dashboard được xem**, không phải hứa hẹn dữ liệu “real-time 30 giây”. Đặt refresh cùng khu vực time picker có ích nhưng cần tránh:
- Giấu refresh khiến người dùng không biết dashboard đang đứng yên hay tự cập nhật.
- Đặt refresh quá nhanh cho 20 panel nặng và nhiều người cùng xem.
- Mặc định mọi datasource có độ mới bằng nhau.
- Gắn một ô `Last updated now` nếu ô đó chỉ là lúc query chạy, không phải timestamp của mẫu mới nhất.

Một panel **sample age (s)** hoặc chú thích **expected ingest lag** gần các KPI sẽ giúp người xem phân biệt **đang xem mẫu mới** với **vừa gửi request lại tới datasource**.

### 11.1. Lịch dashboard khác alert evaluation

**Grafana-managed alert rules** được đánh giá ở backend theo lịch riêng; việc chọn refresh 5s trên dashboard không khiến alert tự đánh giá mỗi 5s. Nếu cần phản ứng theo SLO, thiết kế alert rule và chính sách **No Data/Error** riêng. Dashboard chỉ là giao diện quan sát của con người.

## 12. Khi chọn All và filters nhiều cấp, người xem thực sự đang so sánh gì?

Ví dụ chọn:
- `Environment = prod`.
- `Service = All`.
- `Region = ap-southeast-1`.
- `Time = Last 30 minutes`.

Một bảng xếp hạng theo service có thể cho **lỗi trong region đã chọn**, không phải lỗi toàn bộ production. Nếu người dùng thấy hàng `catalog` đứng đầu và chia sẻ kết quả là “catalog lỗi nhiều nhất trong production”, phát biểu đó **bỏ mất bộ lọc region**.

Bản tóm tắt ngữ cảnh nên được lặp lại ở nơi cần thiết, nhất là khi:
- Chụp screenshot **không bao gồm phần variables/time picker**.
- Xuất ảnh/CSV của một panel riêng.
- Truy cập một **panel link** không truyền variables.
- Mở chế độ kiosk/TV mà native controls có thể bị ẩn.
- Dashboard được nhúng trong một giao diện khác.

Có thể dùng mô tả panel như **“5xx count theo service, prod / selected region, last selected range”**, hoặc interpolation tên biến trong title/description nếu tính năng và cú pháp bản Grafana cho phép. Không dùng một câu hard-code `prod` khi dropdown thực sự có thể chọn `staging`.

### 12.1. SLI tổng và SLI từng nhóm là hai câu hỏi

PromQL với `sum by (service)` trả **nhiều tỷ lệ theo service**. Với `Service=All`, không có nghĩa biểu đồ này hiển thị **một tỷ lệ lỗi tổng**. Để có tỷ lệ tổng trong tập được chọn, phải lấy:

```text
total_error_rate_pct =
  100 × sum(5xx_request_rate trên các service đã chọn)
        / sum(all_request_rate trên các service đã chọn)
```

Không lấy trung bình đơn giản các tỷ lệ lỗi của các service có traffic rất khác nhau. Tên panel và legend nên chỉ ra **“by service”** hay **“overall”** để người xem không nhầm dữ liệu do filter All tạo ra.

## 13. Ad hoc filters và biến thường: ranh giới hiển thị

Một số datasource trong Grafana hỗ trợ **ad hoc filters**, cho phép người dùng thêm điều kiện key/operator/value mà không phải tạo trước từng dropdown riêng. Đây là công cụ thuận tiện cho điều tra, nhưng cần làm rõ phạm vi:

- Không phải mọi datasource/plugin đều hỗ trợ hoặc thực thi ad hoc filters theo cùng cách.
- Một filter có thể ảnh hưởng **các queries sử dụng datasource tương ứng**, không mặc nhiên ảnh hưởng Loki, Tempo, SQL và Prometheus đồng thời.
- Một ad hoc filter **không nhất thiết tương đương** chọn biến `Service` ở đầu dashboard; có thể có hai lớp điều kiện chồng lên nhau.
- Nếu người dùng thêm `instance=pod-a` rồi quên xóa, toàn bộ dashboard có thể chỉ còn một phần dữ liệu.

**Thiết kế dễ nhận biết:** chỉ dùng ad hoc filters khi thực sự phục vụ phân tích linh hoạt; gắn nhãn, vị trí và mô tả giúp người xem thấy **đang có điều kiện bổ sung**. Trước khi chia sẻ kết luận, kiểm tra cả dashboard variables lẫn ad hoc filters đang hoạt động.

## 14. Khi drilldown, phải mang theo khoảng thời gian và đối tượng

Một dashboard tốt dẫn người xem từ triệu chứng **error rate tăng** sang nguyên nhân qua Explore, Loki và Tempo. Nếu đường chuyển trang đánh mất time range hoặc biến service, người dùng rất dễ xem **một tập dữ liệu khác**.

```mermaid
flowchart TD
    A["Dashboard: prod / checkout / 14:05–14:20"]
    B["Panel: 5xx tăng tại 14:10"]
    C["Drilldown: route=/payment, giữ time range"]
    D["Explore Loki: lọc log theo labels thật"]
    E["Tempo: mở trace ID phù hợp"]
    F["Đối chiếu span, error rate và thời điểm"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
```

**Thông tin tối thiểu cần giữ** khi điều tra một spike:
- `from`/`to` hoặc khoảng thời gian tương đương.
- `environment`, `service`, `cluster`/`namespace` nếu là một phần scope.
- `region`, `route`, `instance` khi người dùng đã thu hẹp sự cố.
- Datasource/tenant đúng quyền và đúng labels.
- Với Tempo, **trace ID** từ log/exemplar/trace search đáng tin; không suy một trace ID từ thời gian và service.

Không phải link nào cũng truyền toàn bộ các biến tự động. Cần kiểm tra loại **Dashboard link**, **Panel link**, **Data link** hoặc tính năng mở Explore trong bản Grafana đang dùng.

## 15. Ví dụ truyền ngữ cảnh bằng URL và biến Grafana

Một số phiên bản Grafana cho phép truyền time range qua **from/to** và dashboard variables qua tham số **`var-<variable-name>`**. Một liên kết minh họa (không phải URL sẵn dùng cho mọi hệ thống):

```text
https://grafana.example/d/checkout-detail/checkout-detail
  ?from=1700000000000
  &to=1700001800000
  &var-environment=prod
  &var-service=checkout
```

Trong một dashboard thực, **không hard-code các mốc thời gian cũ**. Khi hỗ trợ, các biến nội bộ như `${__url_time_range}` có thể giúp mang theo khoảng thời gian hiện tại; bạn cần kiểm tra cú pháp URL cuối và URL encoding ở editor.

Ví dụ **ý tưởng** cho một data link:

```text
/d/checkout-detail/checkout-detail
  ?${__url_time_range}
  &var-environment=${environment}
  &var-service=${service}
```

**Cần kiểm tra trước khi dùng:** đường dẫn/UID dashboard đích, cách interpolate/encode variables, lựa chọn nhiều giá trị, quyền truy cập và time range thực tại panel đích. Các tham số trong ví dụ cần **được tạo đúng theo bản Grafana và datasource**, không paste nguyên vào production mà chưa test.

### 15.1. Khi target có tên biến khác

Dashboard tổng quan dùng `service`, dashboard chi tiết dùng `app`. Link truyền `var-service` không mặc nhiên cập nhật `app` của dashboard đích. Phải ánh xạ rõ **`var-app=<giá trị service hiện tại>`** nếu phù hợp mô hình, hoặc thống nhất tên biến giữa các dashboard.

### 15.2. Multi-select cần kiểm tra kỹ

Một dashboard có thể chọn `Service = checkout, catalog`. Với URL, phiên bản và cú pháp target có thể yêu cầu nhiều tham số lặp hoặc một hình thức encoding riêng. Một URL chỉ chứa `var-service=checkout` sẽ **đánh mất catalog**. Hãy thử ba trường hợp: một service, nhiều services và All.

### 15.3. Chia sẻ link không đồng nghĩa chia sẻ quyền

Một link hợp lệ có thể dẫn tới dashboard/datasource mà người nhận **không có quyền xem**. Đừng sửa quyền hoặc nhúng token vào URL để “chữa” việc này. Tuân thủ RBAC, datasource permissions, tenant isolation và chính sách chia sẻ của tổ chức.

## 16. Liên kết sang Loki và Tempo: giữ scope nhưng không giả định labels giống nhau

### 16.1. Từ metrics sang Loki

Giả sử Prometheus dùng label `service`, còn Loki có `service_name`; khi từ dashboard chuyển tới Explore Loki, bạn cần chọn đúng datasource và xây LogQL theo **nhãn thực có**:

```logql
{environment="prod", service_name="checkout"} |= "timeout"
```

Đừng sao chép máy móc selector PromQL `service=...` vào LogQL nếu Loki không có nhãn đó. Nếu data links được cấu hình qua derived fields hoặc correlation actions, kiểm tra **đúng route/trace ID/time range**.

“Không thấy logs” có thể là **không có sự kiện**, nhưng cũng có thể do lọc sai, retention, ingest lag hoặc mất pipeline. Không coi log trống là bằng chứng lỗi HTTP đã về 0%.

### 16.2. Từ log sang Tempo

Khi log có `trace_id`, bạn có thể mở trace trong Tempo bằng derived field/data link đã được cấu hình; chỉ khi ID có thật và tenant/datasource phù hợp. Một trace không có trong kết quả có thể do **sampling, ingest/search lag, retention** hoặc quyền, không chứng minh request không xảy ra.

Ví dụ truy vấn tìm trace theo service khi Tempo hỗ trợ TraceQL:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Đây là tìm kiếm **traces/spans phù hợp**, không phải số request lỗi trên toàn hệ thống. Khi drilldown, **giữ phạm vi thời gian và service** để có tương quan, nhưng đồng thời phân biệt rõ loại tín hiệu đang xem.

## 17. Vùng nhìn đầu tiên, Rows và việc giữ điều khiển khi cuộn

Trên dashboard dài, người dùng có thể cuộn qua nhiều Rows. Time picker và variables ở phần giao diện chung có thể vẫn truy cập được nhưng **không phải lúc nào cũng luôn hiện trên màn hình** (tùy bố cục/viewport/phiên bản). Không giả định có tính năng sticky controls tùy chỉnh khi bản đang chạy không có.

Một số nguyên tắc:

1. **Nhóm các biến quan trọng ở vị trí dễ tìm** và đặt tên mô tả ngay từ đầu.
2. **Giữ header panel/row mô tả scope** để khi chụp một phần màn hình người xem còn biết đơn vị và tập dữ liệu.
3. Nếu Row có time override hoặc điều kiện khác, **ghi rõ ngay tên Row/panel**.
4. Tránh nhân bản hàng loạt dropdown chỉ để giả lập thanh lọc ở từng Row; nhiều control có thể **không đồng bộ** gây nhầm lẫn.
5. Trong chế độ kiosk/embed có thể ẩn thanh điều khiển, phải bổ sung **context mô tả** hoặc lựa chọn hiển thị được hỗ trợ nếu người xem cần biết filter/time range.
6. Với màn hình hẹp, kiểm tra dropdown nào cần mở thêm thao tác, tên biến nào bị cắt, và có đọc được **giá trị đã chọn** hay không.

**Thiết kế trách nhiệm:** người vận hành phải biết **cần nhấp ở đâu để sửa thời gian/phạm vi**; người đọc screenshot phải biết ít nhất **phạm vi đã dùng** khi ra quyết định.

## 18. Mặc định an toàn, trạng thái đầu vào và bookmark

Một dashboard được lưu với những lựa chọn ban đầu. Ngoài ra, link từ người khác hoặc tham số URL có thể đặt lại time range và variables. Người thiết kế cần xác định điều gì là **mặc định hợp lý** và cách người xem biết đang ở một trạng thái khác mặc định.

### 18.1. Lựa chọn mặc định

Với dashboard phục vụ production:

- Chọn **environment mặc định** theo mục tiêu và quyền, tránh tình trạng mở dashboard prod nhưng dữ liệu staging.
- Chọn time range đủ gần để nhận biết vấn đề hiện tại, ví dụ `Last 30 minutes`; không mặc định `Last 90 days` khiến query rất nặng nếu không cần.
- Đặt refresh phù hợp **nhịp dữ liệu sẵn sàng**, không ngắn nhất theo cảm tính.
- Biến `service` có thể mặc định một service theo mục tiêu dashboard; tránh `All` quá rộng gây tải lớn.
- Với biến query/list, kiểm tra giá trị mặc định thực sự còn có trong datasource.
- Nếu dashboard cần báo cáo lịch sử, có thể đặt **time range cố định hoặc lưu link chia sẻ** để người xem cùng một cửa sổ.

Không giả định cứ `Save dashboard` là tất cả trạng thái filter/time picker trong mọi phiên bản sẽ được lưu theo cùng cách. Phân biệt **cấu hình mặc định dashboard**, **trạng thái người dùng trong phiên xem** và **query parameters của URL**; kiểm tra bằng reload và mở bằng liên kết mới.

### 18.2. Khi chia sẻ hoặc bookmark

Trước khi chia sẻ link điều tra:

1. Chọn đúng `environment` và `service`.
2. Thu hẹp time range tới khoảng liên quan; ghi timezone trong ticket.
3. Xác minh URL hoặc tính năng chia sẻ giữ những biến cần thiết.
4. Mở lại link ở một phiên xem khác có quyền phù hợp.
5. Đảm bảo URL không chứa secrets, user identifiers hoặc raw log messages không cần thiết.

Một bookmark hôm nay tới `Last 15 minutes` sẽ chỉ **15 phút gần thời điểm mở**, không phải luôn giữ incident ngày hôm nay. Nếu cần bằng chứng cố định, dùng **absolute from/to** đúng timezone hoặc một cách chia sẻ snapshot được tổ chức cho phép.

## 19. Case study: các panel “đều xanh” vì một biến cũ và time override

Một nhóm SRE mở dashboard `Payments overview` lúc 14:30 khi production vừa phát sinh lỗi thanh toán. Ở hàng đầu, Stat 5xx rate báo `0,1%` màu xanh; người trực ca định đóng incident. Nhưng một Time series bên dưới cho thấy số lỗi lớn hơn nhiều.

Sau khi kiểm tra, họ phát hiện:

| Thành phần | Cấu hình đang có | Hệ quả |
| --- | --- | --- |
| Variable `Environment` | `staging` từ một bookmark cũ | Stat có thể đang đo staging |
| Variable `Service` | `checkout` | Đúng service nhưng sai environment |
| Time picker | `Yesterday 14:00–15:00` | Không đo incident hiện tại |
| Panel time override | Một chart dùng `Last 15m` | Chart nhìn vào khung thời gian khác |
| Query error count | Cố định `environment="prod"` | Panel này nhìn production dù dropdown hiển thị staging |
| Deep link tới Loki | Không truyền time range hoặc service | Explore mở dữ liệu không cùng phạm vi |

**Điều gì đã sai?** Mỗi panel có thể trả dữ liệu, nhưng dashboard đã kết hợp **ba phạm vi thời gian và hai environments** trong cùng một trang mà không cho người dùng nhận biết.

Hướng khắc phục:

1. Đặt lại **Environment = prod**, `Service = checkout` và time range của incident; xác nhận timestamp/timezone.
2. Kiểm tra **Query Inspector** của tất cả KPI chính: có dùng biến scope đúng không?
3. Ghi rõ những panel có **time override** và bỏ những ngoại lệ không có mục đích.
4. Thiết kế lại header: tên dashboard nêu production checkout, variables quan trọng dễ nhìn, time picker/refresh rõ.
5. Sửa link drilldown để giữ `environment`, `service`, time range; ánh xạ khác tên label khi mở Loki.
6. Thêm **sample age/freshness**; không suy số xanh/No data là hệ thống khỏe.
7. Mở lại dashboard bằng link đã lưu và thử các trường hợp staging, prod, absolute time, relative time.

**Bài học:** sai phạm vi có thể tạo báo cáo sai mà **không có một lỗi truy vấn nào**. Vì vậy, time picker và bộ lọc là một phần của **độ tin cậy dữ liệu**, không chỉ là chi tiết giao diện.

## 20. Quy trình cấu hình và kiểm thử trong Grafana

Thực hiện trên dashboard thực hành hoặc bản sao được phép sửa; không thay đổi nguồn provisioning/production khi chưa có quyền.

### Bước 1 — Xác định “hợp đồng ngữ cảnh”

Viết rõ dashboard chủ yếu dành cho ai và câu hỏi nào: ví dụ “trực ca checkout prod, cần thấy tình trạng 30 phút gần nhất theo cluster và route”. Xác định những biến **bắt buộc**, những biến **tùy chọn** và panel nào có ngoại lệ time range.

### Bước 2 — Tạo variables dễ đọc

Trong cài đặt dashboard variables (tên menu tùy phiên bản), tạo `environment`, `cluster`, `service`, `route` nếu hữu ích. Dùng label hiển thị có nghĩa. Chọn giá trị mặc định và quyền truy cập phù hợp. Với query variables, xác nhận datasource/labels thực tế và điều kiện lọc theo biến cha.

### Bước 3 — Cấu hình time picker

Chọn khoảng phù hợp, ví dụ `Last 30 minutes`, time zone mong đợi và refresh có lý do. Thử chuyển sang **absolute time** của một incident giả lập, bảo đảm panel time series, annotations và links còn bám đúng mốc. Nếu hệ thống có ingest lag, ghi chú thay vì âm thầm lùi toàn bộ dashboard mà không giải thích.

### Bước 4 — Dây biến vào query thật

Với Prometheus và Loki, dùng selector phù hợp cho single/multi-value; với SQL, dùng định dạng interpolation phù hợp datasource. Mở Explore/Inspect để kiểm tra query đã được nội suy và dữ liệu có đúng scope. Không đặt `env` dropdown mà để query cố định `environment="prod"` nếu người dùng có thể chọn staging.

### Bước 5 — Kiểm thử một, nhiều và All

Lần lượt chọn:
- Environment = prod, Service = checkout.
- Environment = prod, Service = checkout + catalog.
- Environment = staging, Service = checkout (nếu tồn tại).
- Service = All trong một environment.
- Một service/route không còn tồn tại.

Ghi lại số series/rows và ý nghĩa của panel. Kiểm tra dữ liệu **thiếu vì filter không khớp** khác với **giá trị numeric 0**.

### Bước 6 — Kiểm tra mọi panel dùng scope chung

Chọn hai giá trị environment khác nhau. Nếu một panel không đổi, xem liệu nó:
- Cố tình có scope khác và đã ghi nhãn;
- Dùng biến khác/biến hard-coded;
- Đang lấy kết quả cache hoặc dữ liệu không thay đổi;
- Có transformation/limiting ẩn thay đổi ý nghĩa kết quả.

Không tự kết luận panel hỏng chỉ từ việc giá trị không đổi: một metric có thể thực sự giống nhau ở hai phạm vi; cần xem **query và labels**.

### Bước 7 — Thêm link điều tra

Cấu hình link từ `5xx rate` hoặc route trong Table sang dashboard chi tiết, Explore Loki/Tempo nếu hệ thống có. Test single/multi-select, absolute/relative range và người dùng khác quyền. Mục tiêu là **mở đúng dịch vụ trong đúng khoảng thời gian**.

### Bước 8 — Kiểm tra giao diện ở màn hình hẹp

Xem dropdown và time picker có dễ tìm không, nhãn biến có bị cắt không, có đọc được giá trị đang chọn không. Nếu người dùng cuộn sâu, panel title/description có đủ scope không? Nếu dùng kiosk, phần header còn cho biết đang xem dữ liệu nào không?

### Bước 9 — Lưu và xác minh lại

Save dashboard theo quyền. Nếu dashboard do **provisioning/Git** quản lý, cập nhật nguồn theo quy trình hoặc dùng bản sao thực hành. Reload và mở bằng URL mới, xác minh time range, refresh, selected variables, panel exceptions, data links và ngữ cảnh đầu tiên đã rõ.

## 21. Bảng lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra/sửa |
| --- | --- | --- |
| Dashboard ghi `Production` nhưng panel toàn dữ liệu staging | Variable cũ/URL hoặc query hard-coded | Xem selected value, inspect selector và query |
| Dropdown Service đổi nhưng một panel không đổi | Query không tham chiếu biến hoặc scope khác | Xem query sau nội suy; ghi nhãn ngoại lệ |
| Đổi Environment làm Service trở thành giá trị không hợp lệ | Cascading variable không refresh/không lọc theo cha | Sửa query biến và lịch refresh của biến |
| `All` trả quá nhiều dữ liệu, dashboard chậm | Custom All regex quá rộng, cardinality lớn | Giới hạn scope và kiểm tra selector/query |
| `All` không trả data trong SQL | Dùng chữ `All` như một value thật hoặc interpolation sai | Thiết kế logic All cho SQL, test query sinh ra |
| Service multi-select chỉ có một kết quả | Matcher exact hoặc URL chỉ truyền một value | Kiểm tra regex interpolation và tham số link |
| Panel error rate 0% khi traffic biến mất | Điền missing=0, sample stale hoặc mẫu số 0 | Thêm traffic/freshness, kiểm tra No data |
| Một chart bắt đầu trước 24 giờ còn KPI chỉ 15 phút | Panel time override | Ghi nhãn hoặc đồng nhất range |
| Hai panel có mốc 14:10 khác nhau | Timezone hoặc clock skew | Kiểm tra timezone, UTC và timestamps nguồn |
| Refresh 5s nhưng dữ liệu chỉ đổi mỗi phút | Scrape/ingest/caching chậm hơn refresh | Đo sample age và query cost |
| Link sang Explore mở Last 1h thay vì incident | Không truyền from/to | Kiểm tra link time range và URL cuối |
| Link sang Loki trả No logs | Sai service label, tenant, window hoặc ingest lag | Đối chiếu labels và query Loki thật |
| Query mới trả No data sau đổi Service | Selector không khớp hoặc biến con stale | Thử query tối giản và danh sách labels |
| Screenshot không cho biết chọn service nào | Thanh controls nằm ngoài ảnh/kiosk | Ghi context trong mô tả, tên và báo cáo |
| Hai dashboards có biến `service` và `app` | Deep link không ánh xạ biến | Chuẩn hóa tên hoặc truyền tham số đích đúng |
| User xem được link nhưng không xem được datasource | Thiếu quyền/Grafana RBAC/tenant isolation | Dùng quyền đúng; không đưa token vào URL |
| Sau Save/reload mất default filters | Trạng thái URL/phiên khác cấu hình dashboard hoặc provisioning ghi đè | Kiểm tra nguồn quản lý, mặc định và link |

## 22. Bài thực hành: giữ ngữ cảnh qua một incident checkout

**Bối cảnh giả định:** checkout trên environment `prod` có tỷ lệ lỗi tăng quanh 14:10. Dashboard có Prometheus cho metrics, Loki cho logs và Tempo cho traces; nếu môi trường thực hành không có đủ ba datasource, thực hiện những bước có sẵn và nêu giới hạn.

### Nhiệm vụ A — Thiết kế điều khiển

Tạo phần điều khiển dễ nhận biết với:
- `Environment`: prod/staging.
- `Service`: checkout/catalog.
- `Route`: All hoặc một route cụ thể.
- Time picker: `Last 30 minutes`, một giá trị refresh phù hợp dữ liệu thực.
- Một ghi chú về timezone và mức độ trễ dữ liệu dự kiến nếu cần.

Giải thích vì sao một dropdown tên `ns` bị ẩn có thể làm người dùng hiểu sai phạm vi, nếu namespace thực sự quyết định tập dữ liệu.

### Nhiệm vụ B — Xác minh trong Explore

Chạy ít nhất một PromQL dùng variables. Thử `Service=checkout`, sau đó `Service=All`. Ghi xem query trả **một series tổng hay nhiều series `by(service)`**, các labels và mẫu số error rate ra sao.

### Nhiệm vụ C — Thử ngoại lệ thời gian

Đặt một panel baseline dùng `Last 24h` nếu phiên bản có hỗ trợ, trong khi dashboard dùng `Last 30m`. Đổi tên panel ghi rõ **baseline 24h**. Đảm bảo khi so spike 14:10, người xem biết hai panel không cùng cửa sổ.

### Nhiệm vụ D — Drilldown

Chọn route có 5xx, tạo link tới dashboard chi tiết/Explore. Test xem giá trị `environment`, `service`, `route`, absolute time range có còn đúng sau khi mở link không. Với Loki, chuyển matcher label theo cấu trúc thực tế; với Tempo, mở một trace ID được instrument nếu có.

### Nhiệm vụ E — Kiểm tra giả thuyết sai

Cố tình để một panel query cố định `service="catalog"` trong bản thực hành nhưng chọn `Service=checkout`. Dùng Query Inspector chứng minh sự khác biệt, sau đó sửa query hoặc ghi nhãn ngoại lệ có chủ đích. Không thực hành gây sai phạm vi trên dashboard sản xuất.

### Nhiệm vụ F — Kiểm thử người dùng

Đưa dashboard cho một người chưa tham gia thiết kế và hỏi:
1. Hiện đang xem environment, service và time range nào?
2. Dashboard đang refresh theo lịch nào, và số liệu có thực sự mới không?
3. Panel nào dùng time override?
4. `Service=All` nghĩa là All trong phạm vi nào?
5. Nhấp đâu để xem log/trace đúng incident 14:10?
6. Nếu một panel khác scope mà không báo, họ phát hiện bằng cách nào?

Nếu người dùng không trả lời nhanh được từ giao diện/Inspect, hãy sửa **nhãn, vị trí, mô tả hoặc link** trước khi thêm nhiều panel hơn.

## 23. Checklist trước khi chia sẻ dashboard

- [ ] Tiêu đề dashboard mô tả rõ **mục đích và đối tượng quan sát**.
- [ ] Time picker, timezone và auto-refresh **dễ tìm và có ý nghĩa rõ**.
- [ ] Các variables quan trọng có **nhãn dễ hiểu, selected values rõ ràng**.
- [ ] Thứ tự variables phản ánh phụ thuộc thật; thay biến cha không để giá trị con vô hiệu mà không ai biết.
- [ ] Tôi đã thử **single-value, multi-value, All, empty và giá trị cũ**.
- [ ] Mỗi query thật sự dùng những variables cần thiết; không có scope cố định bất ngờ.
- [ ] Các panels cần so sánh dùng cùng time range, timezone, labels, rate windows/units thích hợp.
- [ ] Panel có **time override** hoặc query scope riêng được ghi nhãn rõ.
- [ ] Tôi phân biệt **dashboard refresh, query step/window và ingestion lag**.
- [ ] Trạng thái **No data**, timestamp cũ và traffic bằng 0 không bị tô xanh thành “khỏe”.
- [ ] Tôi biết `All` nghĩa là **tất cả trong tập nào**, có bao gồm mọi tenant/region hay không.
- [ ] Ad hoc filters (nếu có) đang hoạt động **được người xem nhận biết**.
- [ ] Các links giữ **time range, service, environment, region/route** đúng ngữ cảnh.
- [ ] Labels khác nhau của Prometheus, Loki và Tempo được ánh xạ rõ khi drilldown.
- [ ] Trên màn hình hẹp, kiosk hoặc screenshot, người xem vẫn biết **đang nhìn dữ liệu nào**.
- [ ] Tôi đã thử Save/reload và mở link trong một phiên khác để xác minh defaults/permissions.
- [ ] Dashboard hoặc nguồn provisioning được cập nhật theo **đúng quyền và quy trình**.

**Câu hỏi 1:** Time picker là `Last 1 hour`, query dùng `rate(...[5m])` và dashboard refresh 30 giây. Ba mốc này quyết định những khía cạnh khác nhau nào? Vì sao không thể kết luận datasource có mẫu mới mỗi 30 giây?

**Câu hỏi 2:** Người dùng chọn `Environment=prod, Service=All` và `Region=ap-southeast-1`. Bảng Top services trả catalog đứng đầu. Hãy viết một câu kết luận **đúng phạm vi** và giải thích vì sao câu “catalog lỗi nhất toàn production” có thể sai.

**Câu hỏi 3:** Một dashboard có `Service=checkout`; panel RPS dùng `service=~"$service"` nhưng panel p95 dùng `service="catalog"`. Bạn sẽ phát hiện, ghi nhận và sửa thế nào?

**Câu hỏi 4:** Một link sang Loki giữ `service` nhưng không giữ time range; một link khác giữ time range nhưng dùng label `service` trong khi Loki chỉ có `service_name`. Mỗi link dẫn đến sai lệch gì, và bạn sẽ kiểm thử thế nào?

**Câu hỏi 5:** Sau khi chọn `Environment=staging`, dropdown Service vẫn chọn một service chỉ tồn tại trong prod, còn dashboard báo No data. Hãy kiểm tra cascading variable, lịch refresh của variable, Query Inspector và backend theo thứ tự phù hợp.

**Ghi nhớ:** trong Grafana, **điều khiển thời gian và bộ lọc chính là phần đầu của câu trả lời**. Một dashboard có thể vẽ đúng nhưng khiến người vận hành kết luận sai nếu người xem không biết **khoảng thời gian, phạm vi và những ngoại lệ** đang áp dụng. Hãy giữ controls dễ nhận biết, scopes nhất quán, links bảo toàn ngữ cảnh và luôn kiểm chứng query thật trước khi ra quyết định.

