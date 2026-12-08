# Tạo luồng đi từ tổng quan đến dashboard chi tiết trong Grafana

## 1. Tại sao dashboard cần một luồng điều tra thay vì chỉ một trang nhiều panel?

Một dashboard **tổng quan (overview)** có nhiệm vụ giúp người trực nhanh chóng phát hiện bất thường: HTTP 5xx ratio của `checkout` tăng, p95 latency đột biến hoặc một nhóm pod mất scrape. Sau khi nhận biết, người trực cần trả lời sâu hơn: **lỗi xảy ra ở route nào, thuộc môi trường nào, từ lúc nào, log nào liên quan và có trace nào cho thấy dependency chậm?**

Nếu tổng quan nhồi tất cả biểu đồ, bảng, log và trace vào một trang, người xem phải cuộn nhiều, truy vấn dễ nặng và khó xác định hành động tiếp theo. Ngược lại, một overview chỉ có vài số liệu mà **không có đường sang chi tiết** khiến mỗi lần điều tra phải tìm dashboard thủ công và nhập lại bộ lọc.

Giải pháp là thiết kế **luồng điều hướng có ngữ cảnh**:

**Tổng quan → dashboard chi tiết → Explore logs/metrics → trace cụ thể**, với service, environment, khoảng thời gian và các trường định danh được truyền có kiểm soát.

Trong chương **Liên kết tương tác** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`, người học thiết kế dashboard Grafana truy vấn, trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; kết hợp Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Sau bài học, người học có thể

1. Thiết kế một **cây điều hướng** từ dashboard tổng quan tới bảng/biểu đồ chi tiết mà người trực hiểu được.
2. Phân biệt **dashboard links**, **panel links**, **data links** và các liên kết chuyên biệt giữa Loki–Tempo hoặc từ exemplars.
3. Truyền đúng **time range, service, environment, route/pod** và biết khi nào cần giữ **khoảng thời gian tuyệt đối**.
4. Chọn giá trị từ **series label, field cùng hàng trong Table hoặc dashboard variable** theo đúng ngữ cảnh điểm được nhấp.
5. Kiểm tra URL interpolation/encoding, biến đa giá trị, quyền truy cập, No data và sự khác nhau giữa tên nhãn ở các nguồn.
6. Tạo một dashboard Details không chỉ mở được mà **thực sự tái hiện cùng sự cố** khi người dùng chuyển từ Overview.

> **Nguyên tắc:** Một liên kết drilldown đúng phải giữ được **“điều tra đối tượng nào, trong môi trường nào và vào thời điểm nào?”**. Chỉ mở đúng dashboard nhưng mất service, tenant hoặc khoảng sự cố là **chưa hoàn thành luồng điều tra**.

## 2. Luồng từ tổng quan đến chi tiết gồm những cấp nào?

Một luồng thường có bốn cấp, mức độ chi tiết tăng dần:

| Cấp | Mục tiêu người dùng | Cách hiển thị gợi ý | Hành động tiếp |
|---|---|---|---|
| **L0 – Tổng quan hệ thống** | Dịch vụ/vùng nào cần chú ý? | Stat SLI, Time series error ratio/p95, Table Top N | Chọn service hoặc điểm bất thường |
| **L1 – Chi tiết dịch vụ** | Route, pod hay dependency nào đóng góp? | Time series theo route, Table theo pod, thông tin deploy | Lọc sâu route/pod và thời gian |
| **L2 – Khám phá tín hiệu** | Log, metric hay truy vấn nào giải thích spike? | Explore Prometheus/Loki, panel Logs, chú giải metric | Mở log cụ thể hoặc trace ID |
| **L3 – Một request/trace** | Span nào chậm, lỗi thuộc dependency nào? | Tempo Trace view/waterfall | Đối chiếu các spans, thời điểm và log |

```mermaid
flowchart TD
    O[Overview: tất cả service<br/>throughput, 5xx ratio, p95]
    D[Details: service = checkout<br/>route, pod, dependency]
    M[Explore Prometheus<br/>cùng service và thời gian]
    L[Explore Loki<br/>logs cùng service, environment]
    T[Tempo Trace view<br/>một trace_id cụ thể]
    O -->|Dashboard / Data link<br/>giữ biến + time| D
    D -->|Panel / Data link| M
    D -->|Panel / Data link| L
    L -->|Derived field / link<br/>trace_id| T
    D -->|Exemplar / data link<br/>nếu hỗ trợ| T
```

**Không phải dashboard nào cũng cần đủ bốn cấp.** Hệ thống nhỏ có thể dùng Overview và một dashboard Details; hệ thống lớn nên phân nhánh theo service/region/cluster để tránh query rộng. Điều quan trọng là **mỗi lần nhấp giảm phạm vi điều tra** và người trực biết sẽ thấy gì ở trang đích.

### 2.1. Một hành động điều hướng nên trả lời một câu hỏi rõ

Ví dụ:

- Trên **Stat “HTTP 5xx ratio: 3,2%”**: link “Xem chi tiết lỗi của checkout”.
- Trên **Table Top services**: link ở từng hàng “Xem service này”, không mở Details của một service cố định.
- Trên **Time series p95**: link “Khám phá latency trong khoảng đang chọn”.
- Trên **Logs**: link từ một `trace_id` đến **trace chính xác** trong Tempo.

Đặt tên link theo **đích và mục đích**, không chỉ “More”, “Click here” hoặc “Details” khi có nhiều lựa chọn.

## 3. Phân biệt các loại liên kết trong Grafana

Tùy phiên bản Grafana, loại visualization, data source plugin và giao diện editor, vị trí các tùy chọn có thể khác nhau. Bốn cơ chế dưới đây cần phân biệt ở mức chức năng.

| Loại link | Gắn vào đâu? | Ngữ cảnh sẵn có | Khi nào nên dùng? |
|---|---|---|---|
| **Dashboard link** | Điều hướng cấp dashboard, thường hiện gần phần đầu trang | Dashboard variables và time range | Chuyển Overview ↔ Details hoặc sang tài liệu runbook |
| **Panel link** | Panel cụ thể, thường mở qua menu/tiêu đề panel tùy giao diện | Ngữ cảnh chung của dashboard, panel đang xem | “Mở bản phân tích nâng cao cho biểu đồ này” |
| **Data link** | Một field/giá trị/series hoặc điểm có thể nhấp trong panel | Có thể có **giá trị/labels/row context** của điểm được nhấp | Từ một service trong Table → Details của chính service đó |
| **Link giữa tín hiệu** | Ví dụ derived field Loki → Tempo, exemplars metrics → trace | `trace_id` hoặc dữ liệu tương quan thực | Đi từ log hoặc exemplar tới một trace cụ thể |

**Dashboard link** thường thích hợp để chuyển giữa hai dashboard có vai trò cố định. **Data link** thích hợp khi mục tiêu thay đổi theo **hàng hoặc điểm được nhấp**. **Panel link** thường là một đường điều hướng cố định gắn với panel, có thể mang variables/time range hiện tại.

### 3.1. Data links không phải “Dashboard link đặt ở chỗ khác”

Giả sử một Table trả:

| service | environment | error_ratio |
|---|---|---:|
| checkout | prod | 0.032 |
| catalog | prod | 0.004 |
| payment | prod | 0.019 |

Một link cố định như `/d/service-details?var-service=checkout` dù gắn lên mọi hàng sẽ **luôn mở checkout**; nhấp catalog vẫn sang checkout. Data link có ý nghĩa khi nó sử dụng **giá trị service của chính hàng được nhấp**.

Ngược lại, khi dashboard overview chỉ đang lọc **một service** bằng variable, Dashboard link truyền variable đó thường dễ duy trì hơn việc cố lấy từ từng điểm dữ liệu.

### 3.2. Data link khác Drilldown được cung cấp bởi plugin

Một số phiên bản có tính năng **Explore/Drilldown** chuyên biệt cho metrics, logs hoặc traces. Các giao diện đó có thể cung cấp thao tác tương tác mà không cần tự dựng URL. Tuy nhiên, chúng **không thay thế** yêu cầu thiết kế hai dashboard theo chủ đề và truyền đúng ngữ cảnh khi tổ chức vẫn cần Overview/Details chuẩn.

Khi phiên bản/plugin có sẵn link đến Explore/Tempo, ưu tiên tính năng **chính thức được hỗ trợ**, thử trên instance thật và giữ đường quay lại dashboard gốc.

## 4. Xây “hợp đồng điều hướng”: những gì phải được truyền?

Trước khi tạo link, hãy liệt kê ngữ cảnh mà dashboard đích cần để truy vấn đúng. Ví dụ một dashboard `Checkout – Details` cần:

| Thuộc tính | Vai trò | Bắt buộc? | Nguồn lấy ở Overview |
|---|---|---|---|
| `service` | Phân biệt checkout/catalog/payment | **Có** | Dashboard variable hoặc series/row |
| `environment` | Tránh trộn prod và staging | **Có** | Dashboard variable, row hoặc link policy |
| `from` và `to` | Giữ khoảng thời gian bất thường | **Có** trong điều tra | Time range đang chọn |
| `region` / `cluster` | Thu hẹp nơi lỗi xuất hiện | Tùy dashboard | Variable hoặc metric labels |
| `route` | Chỉ truy vấn một endpoint đã xác định | Tùy cấp chi tiết | Field/label từ panel |
| `pod` | Đi sâu vào workload | Tùy tình huống | Table row hoặc variable |
| `trace_id` | Mở một trace cụ thể | Chỉ khi vào Tempo Trace view | Log field/exemplar có thật |
| `tenant` / data source | Xác định ranh giới dữ liệu đúng | Theo tổ chức | Phải được backend và quyền quản lý |

**Hợp đồng điều hướng** là danh sách tên biến, loại giá trị, miền dữ liệu, nguồn và quy tắc bắt buộc. Nó giúp dashboard Overview và Details không bị lệch sau các lần thay đổi.

### 4.1. Giữ cùng định nghĩa chỉ số

Nếu Overview dùng error ratio ở **ingress**, Details lại tính 5xx ratio ở **service handler**, hai con số có thể khác dù cùng label “HTTP 5xx ratio”. Liên kết đúng service/time range chưa đủ: người học cần giữ rõ **điểm đo, tử/mẫu, cửa sổ rate và đơn vị**.

Ví dụ, Overview hiển thị tỷ số `0.032` với Unit Percent (0.0–1.0) thành **3,2%**; Details phải nhận biết đây là **ratio 0–1**, không phải percent đã nhân 100. Nếu Details dùng `100 * ratio` thì chọn Percent (0–100), không được nhân 100 hai lần.

### 4.2. Giá trị service khác nhãn hiển thị

Một dropdown có thể hiển thị **“Checkout API”** nhưng value thực để query là `checkout`. Link phải truyền **value mà datasource hiểu**, không lấy text đẹp mắt làm filter nếu chúng khác nhau.

Nên chuẩn hóa tên biến ở hai dashboard thành cùng `service`, `environment` và `region` khi có thể. Nếu một nơi dùng `service` còn dashboard đích dùng `app`, link cần ánh xạ **đúng tên biến đích**; Grafana không tự biết `service` và `app` là cùng một khái niệm.

### 4.3. Mở liên kết không tạo quyền truy cập

Giá trị `var-environment=prod` trong URL chỉ là lựa chọn filter. Người xem **không được cấp quyền prod** nhờ sửa URL; quyền data source, tenant và backend phải thực thi độc lập. Không đưa API key, token, mật khẩu, email hoặc định danh nhạy cảm vào query parameters.

## 5. Thiết kế hai dashboard có trách nhiệm riêng

### 5.1. Dashboard A: “Service Observability – Overview”

Mục tiêu: trả lời **“ở đâu và khi nào có vấn đề?”** trong một cái nhìn.

Các phần đề xuất:

1. **Biến lọc:** `environment`, `service`, `region` khi dữ liệu hỗ trợ.
2. **Stat:** tỷ lệ HTTP 5xx gần nhất, throughput hiện tại, p95 latency gần nhất.
3. **Time series:** lịch sử 5xx ratio, throughput và p95 trên cùng time range.
4. **Table:** Top service/route theo số lỗi hoặc tỷ lệ lỗi (ghi rõ tiêu chí, mẫu số và cửa sổ).
5. **Tình trạng telemetry:** No data/scrape/ingest freshness để không coi thiếu dữ liệu là khỏe.
6. **Link có nhãn:** “Đi tới chi tiết dịch vụ” và data links ở Table/Time series nếu phù hợp.

Overview nên dùng query đủ nhẹ, phạm vi có chủ ý và **không tải tất cả logs/traces** chỉ để chờ người dùng nhấp.

### 5.2. Dashboard B: “Service Observability – Details”

Mục tiêu: trả lời **“vì sao dịch vụ này bất thường?”**.

Các phần đề xuất:

1. Nhận các biến `service`, `environment` và khoảng thời gian từ Overview.
2. Time series **HTTP 5xx ratio theo route**, cùng logic tử/mẫu của overview.
3. Table **Top routes/pods** theo lỗi, request count và error ratio.
4. Panels **p95/p99 latency, queue, CPU, memory, saturation**, khi source có số liệu.
5. Các panel logs/hoặc links sang **Loki Explore** để đọc log theo service và thời gian.
6. Liên kết tới **Tempo Trace view** qua trace ID từ log/exemplar khi có.
7. Dashboard link **“Quay lại tổng quan”**, giữ time range và biến, tránh phá ngữ cảnh điều tra.

Details có thể nặng hơn Overview, nhưng vẫn phải hạn chế cardinality, bộ lọc và time range. Không mặc định mọi source đều có cùng labels.

### 5.3. Sơ đồ kiến trúc

```mermaid
flowchart LR
    U[Người trực]
    O[Overview dashboard<br/>tìm bất thường]
    D[Details dashboard<br/>lọc service + environment]
    P[Prometheus<br/>metrics]
    L[Loki<br/>logs]
    T[Tempo<br/>traces]
    U --> O
    O -->|Dashboard/Data link<br/>time + variables| D
    D --> P
    D -->|Explore / Logs| L
    L -->|trace_id / derived link| T
    D -->|exemplar / link nếu hỗ trợ| T
    D -->|Quay lại| O
```

## 6. Tạo và chuẩn hóa variables ở hai dashboard

### 6.1. Biến `environment` và `service`

Trong Dashboard settings → Variables (tên menu tùy phiên bản):

```text
Overview dashboard:
  environment: prod, staging        # single-select
  service: checkout, catalog, payment  # single/multi tùy nhu cầu

Details dashboard:
  environment: prod, staging        # cùng tên/giá trị hợp lệ
  service: checkout, catalog, payment  # cùng tên/giá trị hợp lệ
```

Query variable lấy danh sách service từ Prometheus có thể dùng **chế độ truy vấn biến** tương ứng (chẳng hạn label values của metric đã xác minh). Không nhầm cú pháp query variable của plugin với PromQL expression sử dụng trong panel.

**Quy ước:** nếu Details cần một service cụ thể từ hàng được nhấp, cân nhắc **single-select service** ở dashboard đích. Nếu Overview cho phép Multi-value, link tổng quát có thể truyền tất cả các service được chọn, còn data link từ một hàng nên truyền **đúng service của hàng đó**.

### 6.2. Một variable được dùng khác nhau ở các datasource

Giả sử cả Prometheus và Loki đều có label `service`, nhưng Tempo lưu resource attribute `resource.service.name`:

| Datasource | Cách lọc ví dụ | Điều phải kiểm chứng |
|---|---|---|
| Prometheus | `service=~"${service:regex}"` | Metric/label có thật; variable multiselect nội suy đúng regex |
| Loki | `service=~"${service:regex}"` trong stream selector | `service` có thực sự là **stream label** không |
| Tempo | `resource.service.name = "checkout"` hoặc nội suy theo hỗ trợ | TraceQL, attribute, kiểu dữ liệu và templating có được hỗ trợ không |
| PostgreSQL | `service IN (${service:sqlstring})` | Cú pháp SQL, quoted literals và Multi-value |

**Không copy một cách escape biến sang mọi nguồn.** `:regex` phù hợp với regex matcher của PromQL/LogQL; `:sqlstring` phục vụ SQL string literals. TraceQL/Tempo phải kiểm tra tính năng và phiên bản plugin đang dùng.

### 6.3. Include All không tự giống mọi service trong mọi nguồn

Nếu Overview chọn `All`, cách biến mở rộng có thể là danh sách value, custom All value hoặc một biểu thức regex. `.*` trong Prometheus matcher `=~` không có nghĩa như SQL `IN (' .* ')`. Nếu Details cần một service đơn, data link từ Table row nên **truyền service row**, không truyền một lựa chọn All không còn đúng ngữ cảnh.

## 7. Tạo Dashboard link từ Overview đến Details

Dashboard link thường thích hợp với hành động “Xem chi tiết các service đang chọn” khi người dùng muốn rời trang tổng quan.

### 7.1. Quy trình cấu hình qua giao diện

1. **Tạo/lưu dashboard Details trước**, lấy đường dẫn đúng qua giao diện Grafana; không đoán UID từ title.
2. Trong Overview, mở phần **Links** của dashboard theo giao diện phiên bản đang dùng.
3. Tạo link loại **Dashboards** hoặc URL được hỗ trợ, chọn đúng dashboard `Service Observability – Details`.
4. Đặt tiêu đề rõ như **“Mở chi tiết dịch vụ”**.
5. Nếu UI cung cấp tùy chọn **giữ time range** và **chuyển giá trị variables hiện tại**, bật chúng phù hợp.
6. Kiểm tra biến nào thực sự được chuyển: `service`, `environment`, `region`; tránh mang biến không tồn tại ở trang đích.
7. Lưu Overview. Chọn `environment=prod`, `service=checkout`, thu nhỏ time range vào lúc bất thường và bấm link.
8. Ở Details, đối chiếu URL/variable pickers và mốc From/To; sau đó **quay lại Overview** thử lần nữa.

Địa điểm các tùy chọn, cách đặt tên và behavior phụ thuộc phiên bản. Khi Grafana hỗ trợ tùy chọn giữ current variables/time range, **ưu tiên cơ chế UI chính thức** thay vì ghép URL thủ công không được escape.

### 7.2. Ví dụ URL cố định với biến

Một URL dashboard thường có dạng:

```text
/d/<dashboard-uid>/<dashboard-slug>?var-service=checkout&var-environment=prod&from=1760000000000&to=1760000900000
```

Ở đây UID/slug và timestamps là **giá trị minh họa**; không dùng nguyên chuỗi này như link thực. Trong Grafana, `from` và `to` thường có thể nhận epoch milliseconds hoặc các biểu thức thời gian được hỗ trợ. Điều quan trọng: **khoảng thời gian và filter phải được chuyển đến dashboard đích**, không phải con số timestamp cụ thể trong ví dụ.

### 7.3. Giữ thời gian tuyệt đối hay tương đối?

| Trường hợp | Cách dùng hợp lý | Rủi ro khi chuyển |
|---|---|---|
| Theo dõi trực tiếp, “Last 15m” | Relative time range có thể hợp lý | Khi nhấp sau vài phút, mốc tự dịch |
| Điều tra spike lúc 10:15 hôm trước | **Absolute time range** | Nếu đích tự đặt Last 1h sẽ không thấy sự cố |
| Đọc log quanh một điểm đã chọn | Giữ time range rồi thu hẹp có chủ đích quanh mốc | URL chỉ truyền dashboard range, chưa chắc là cửa sổ quanh điểm |
| Chia sẻ báo cáo postmortem | Absolute From/To, timezone và nguồn rõ | Người xem ở timezone khác dễ đọc nhầm giờ |

**Bài học:** Khi đang truy vết sự cố đã xảy ra, nên cố định khoảng thời gian trước khi đi từ Overview sang Details. Khi kiểm tra URL, phân biệt rõ **giờ hiển thị theo timezone** với timestamp tuyệt đối của dữ liệu.

## 8. Panel link và Data link: khi nào đưa vào panel?

### 8.1. Panel link cho đường điều tra chung

Một panel `Checkout p95 duration` có thể có link **“Xem phân tích latency”** dẫn tới dashboard Details/Explore. Link này có thể mang biến service và time range chung, nhưng nó **không nhất thiết biết chính xác điểm dữ liệu nào được nhấp**, tùy cơ chế panel link.

Dùng Panel link khi một hành động là **tự nhiên cho toàn panel**: xem chi tiết latency, tài liệu ngưỡng SLO, runbook kiểm tra dependency.

### 8.2. Data link ở từng hàng Table

Ví dụ Table:

| service | environment | 5xx ratio |
|---|---|---:|
| checkout | prod | 0.032 |
| catalog | prod | 0.004 |

Yêu cầu:

- Nhấp **checkout** → Details với `service=checkout`.
- Nhấp **catalog** → Details với `service=catalog`.
- Cả hai phải giữ `environment=prod` và time range đang xem.

Trong **Field data links**, Grafana cung cấp các biến nội suy phụ thuộc dữ liệu, thường gồm những nhóm:

- `${__data.fields["service"]}`: tham chiếu field cùng hàng, khi visualization/phiên bản có ngữ cảnh row phù hợp.
- `${__data.fields["environment"]}`: lấy môi trường từ field của hàng nếu có.
- `${__value.raw}`: giá trị thô của ô/điểm được nhấp; **chỉ thích hợp nếu chính ô ấy chứa định danh cần truyền**.
- `${__field.name}`, `${__field.labels.service}` hoặc `${__series.name}`: lấy context field/series khi visualization cung cấp và cú pháp được hỗ trợ.

**Quan trọng:** các biến data link **không có cùng giá trị trên mọi loại panel**. Ở Table, `__value.raw` khi nhấp ô `5xx ratio` sẽ là **0.032**, **không phải “checkout”**. Muốn lấy service của hàng, dùng field cùng hàng khi được hỗ trợ và **kiểm tra URL tạo ra**. Với Time series, labels có thể nằm ở metadata series thay vì là cột string; không mặc định `__data.fields["service"]` tồn tại.

### 8.3. Chọn nơi click

Người học cần xác minh:

- Data link được gắn với **field nào** (service, ratio hay toàn bộ series)?
- Người xem phải nhấp **ô, điểm, đường hoặc menu**?
- Nếu panel hỗ trợ chế độ **one-click**, có cần bật để link trực tiếp hoạt động không?
- Tooltip/context menu có hiển thị link với title rõ ràng không?
- Trong trường hợp nhiều links, người dùng có chọn được đúng hành động không?

Không khẳng định mọi Bar chart, Stat, Gauge, Table hoặc Time series có cùng cơ chế nhấp; phụ thuộc visualization, plugin và phiên bản.

## 9. Nội suy URL: dùng biến phù hợp, tránh ghép sai chuỗi

Grafana có hỗ trợ **global variables** và định dạng URL trong những ngữ cảnh data links nhất định. Tên cú pháp, cách encode và chỗ sử dụng cần kiểm tra trên phiên bản/plugin đang chạy.

### 9.1. Truyền toàn bộ dashboard variables và time range

Một số phiên bản Grafana hỗ trợ biểu thức dạng:

```text
${__url_time_range}
${__all_variables}
```

Về mặt mục đích:

- `${__url_time_range}` đại diện tham số khoảng thời gian theo cú pháp URL.
- `${__all_variables}` đại diện tập tham số `var-<name>=...` của variables hiện tại.

Trong những ngữ cảnh được tài liệu Grafana hỗ trợ, `__url_time_range` có thể **đã chứa dấu `?` mở đầu**; không tự thêm dấu `?` thứ hai. Một dạng mẫu có thể dùng là:

```text
/d/<uid>/<slug>${__url_time_range}&${__all_variables}
```

**Chỉ dùng mẫu này sau khi kiểm tra trên UI/preview URL thực tế.** Khi phần biểu thức rỗng, dashboard không có variables, hoặc link URL đã có query string, cách nối `?` và `&` có thể cần điều chỉnh. Nếu Grafana có checkbox/tùy chọn **Include current template variables** và **Keep time range**, sử dụng chúng thường ít rủi ro hơn.

### 9.2. Truyền tường minh một biến

Đối với dashboard đích chỉ cần hai biến đã xác nhận, ý tưởng URL:

```text
/d/<uid>/<slug>?var-service=checkout&var-environment=prod
```

Nếu nội suy giá trị đơn:

```text
/d/<uid>/<slug>?var-service=${service:percentencode}&var-environment=${environment:percentencode}
```

`:percentencode` dùng để escape **phần giá trị URL** khi được hỗ trợ, không đồng nghĩa `:regex` của PromQL hay `:sqlstring` của SQL. Với **Multi-value**, không giả định một chuỗi dấu phẩy sẽ được giải mã thành nhiều lựa chọn ở dashboard đích.

### 9.3. Dùng `:queryparam` đúng vị trí

Ở những phiên bản/ngữ cảnh hỗ trợ formatter này, `${service:queryparam}` có mục đích tạo phần tham số như:

```text
var-service=checkout&var-service=catalog
```

Không viết `var-service=${service:queryparam}` vì sẽ lặp tên tham số. Với nhiều lựa chọn, đường dẫn có thể cần các `var-service` lặp theo quy tắc Grafana; kiểm thử bằng chính giá trị service được chọn.

### 9.4. Biến từ một điểm dữ liệu cần kiểm chứng escaping

Giả sử service chứa ký tự `&` hoặc khoảng trắng. Nếu đưa raw `checkout & payment` trực tiếp vào URL thì `&` có thể bị hiểu như ký tự phân tách tham số. Cần dùng cách encode được **Link editor** hỗ trợ hoặc một cơ chế tạo link có kiểm thử. **Không suy rằng việc tham chiếu field trong Table tự đảm bảo URL-encoding ở mọi plugin/phiên bản.**

**Không đưa secrets/PII vào URL.** Query parameters có thể tồn tại trong lịch sử trình duyệt, log máy chủ hoặc khi người dùng chia sẻ link.

## 10. Một ví dụ về truy vấn Overview từ Prometheus

Giả sử service phát counter `http_requests_total` có labels `service`, `environment` và `status`. Các tên này **chỉ là giả định**, cần xác minh trong Explore.

### 10.1. Throughput theo service

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="${environment}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Đầu ra là **HTTP requests/second**, nếu counter và labels được instrument đúng. Khi `service` cho phép Multi-value, `=~` cùng `:regex` phù hợp hơn `=` để nội suy nhiều tên service. Xác nhận custom All value và ký tự đặc biệt bằng Query inspector; không chỉ nhìn dropdown.

### 10.2. HTTP 5xx ratio theo service

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="${environment}",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="${environment}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Kết quả là **tỷ số 0–1**, không phải 0–100; dùng Unit **Percent (0.0–1.0)**. Ví dụ raw `0.032` hiển thị 3,2%. Khi mẫu số bằng 0/không có data, không tự xem đó là 0% lỗi.

**Điểm quan trọng cho Data link:** nếu Time series trả **một series theo mỗi service**, tên/labels của series có thể giúp truyền service được nhấp. Nếu query bị `sum(...)` bỏ nhãn service, link không thể biết người dùng đang chọn service nào. Hãy giữ các nhãn cần thiết hoặc dùng Table có field service rõ ràng.

### 10.3. Tạo Table Top services có thể nhấp

Khi cần Table Top 5, có thể:

1. Dùng query Instant theo service để có **một tỷ số/giá trị tại thời điểm đánh giá**.
2. Dùng dữ liệu có field/label `service` và `error_ratio`, chuyển thành bảng nếu cần.
3. Sort theo **error_ratio DESC** hoặc **error_count DESC** đúng câu hỏi.
4. Limit 5 **sau** khi đã group/tính/sort, không coi Limit là Top N tự động.
5. Gắn Data link vào field service hoặc cả hàng theo tính năng Table để mở Details cho đúng service.

Không đặt tên “Top 5 bị ảnh hưởng nhiều nhất” nếu chỉ xếp theo tỷ lệ khi có service ít traffic; nên có số lỗi tuyệt đối và tổng requests trong tooltip/bảng nếu cần đánh giá ảnh hưởng.

## 11. Dashboard Details: nhận filter rồi phân tích sâu

Dashboard đích không chỉ cần có các biến trong URL mà còn phải **sử dụng chúng trong query**. Một variable hiển thị `checkout` trên dropdown nhưng panel Details vẫn hard-code `service="catalog"` sẽ gây sai khác khó nhận ra.

### 11.1. Breakdown HTTP 5xx ratio theo route

Giả sử có label `route` chứa **route template** thay vì raw URL (để tránh cardinality cao):

```promql
sum by (route) (
  rate(http_requests_total{
    environment="${environment}",
    service=~"${service:regex}",
    status=~"5.."
  }[$__rate_interval])
)
/
sum by (route) (
  rate(http_requests_total{
    environment="${environment}",
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

Một route có tỷ lệ lỗi cao có thể là điểm tiếp theo để drilldown. Tên label ở nguồn thật có thể là `http_route` hoặc thuộc tính khác; phải xác minh, không tự khẳng định `route` tồn tại.

### 11.2. Top pod hoặc dependency

Details có thể dùng Time series p95, CPU cores, memory bytes hoặc queue depth theo `pod`. Các phép tính phải giữ đúng **unit và ngữ nghĩa**:

- CPU `rate(container_cpu_usage_seconds_total[5m])` thường là **cores**, không tự là % capacity.
- Histogram `histogram_quantile(0.95, ...)` cần buckets phù hợp, không phải Mean của p95 từng pod.
- Query Time series và Stat dùng Last/Max khác nhau có thể cho số khác; ghi rõ phép Reduce.

### 11.3. Loki logs của cùng service và thời gian

```logql
{environment="${environment}", service=~"${service:regex}"} |= "timeout"
```

Đây là **log query**; phù hợp để đọc dòng sự kiện trong Explore/Logs panel. Kết quả rỗng có thể do query sai nhãn, delay, sampling/drop, retention hoặc không có log timeout — **không mặc nhiên là dịch vụ khỏe**.

Nếu có `trace_id` trong một log JSON, Loki có thể cấu hình **derived fields/data links** để mở đúng trace Tempo. Cần xác minh định dạng trace ID, cách trích trường, Tempo data source/UID, quyền và khả năng của plugin.

### 11.4. Tempo trace chi tiết

Một query TraceQL theo resource service (khi hỗ trợ):

```traceql
{ resource.service.name = "checkout" }
```

Truy vấn này tìm traces liên quan service theo khả năng Tempo/plugin và phạm vi thời gian. Nó **không tự chọn** trace cụ thể gắn với log timeout. Muốn mở **một request**, cần **trace ID thật** từ log/exemplar hoặc kết quả tìm kiếm trace.

Một trace chậm chỉ giúp hiểu **đường đi của request ấy**; nó không chứng minh p95 toàn service nếu telemetry bị sampling hoặc population khác.

## 12. Giữ đúng thời gian khi chuyển giữa metrics, logs và traces

### 12.1. Time range là một phần của bằng chứng

Giả sử 5xx spike xuất hiện trong **10:05–10:20, ngày 08/12/2026, Asia/Ho_Chi_Minh (UTC+07:00)**. Overview đang chọn một cửa sổ tuyệt đối bao quanh mốc đó. Nếu Details mở mặc định “Last 1 hour” vào buổi chiều, log hoặc trace của sự cố có thể đã nằm ngoài phạm vi.

Luồng chính xác phải:

1. Giữ From/To khi sang Details.
2. Kiểm tra timezone để tránh nhầm 10:05 địa phương với 10:05 UTC.
3. Khi mở Loki Explore, dùng cùng phạm vi và filter `service/environment`.
4. Nếu log có timestamp khác mốc metric do ingest delay, kiểm tra **event time** và **ingestion time** theo nguồn; không tự kết luận hai sự kiện không liên quan.
5. Khi mở Tempo Trace view theo trace ID, dùng dữ liệu trace thực và kiểm tra retention/availability.

### 12.2. Link theo điểm có thể không tự “zoom quanh điểm”

Một Data link từ điểm 10:12 trên Time series có thể mang `__value.time` hoặc thông tin thời điểm khi tính năng hỗ trợ. Nhưng **truyền một timestamp không tự tạo cửa sổ 10:07–10:17** nếu không có cơ chế tính khoảng và đặt `from/to` phù hợp.

Khi không có thiết lập window-relative-to-click được hỗ trợ, nên **giữ dashboard time range** và để người trực zoom thêm trong Details/Explore. **Không tự viết biểu thức toán trong URL** mà Grafana không hỗ trợ.

### 12.3. Panel time overrides

Một panel Overview có thể đặt **Relative time override** hoặc **Time shift** khác dashboard. Dashboard link dùng time range chung có thể không tương đương phạm vi truy vấn của panel ấy. Khi chuyển từ panel có override, phải giải thích/kiểm tra time scope hoặc thiết kế link riêng phù hợp thay vì mặc định “Keep time range” chắc chắn tái hiện cùng số.

## 13. Hai nguồn telemetry có thể đặt nhãn khác nhau

Một hệ thống thường dùng những tên khác nhau cho cùng đối tượng:

| Khái niệm | Prometheus | Loki | Tempo | Quy tắc điều hướng |
|---|---|---|---|---|
| Dịch vụ | `service="checkout"` | `service="checkout"` hoặc `app` | `resource.service.name="checkout"` | Chuẩn hóa value, ánh xạ nhãn khi cần |
| Môi trường | `environment="prod"` | `env="prod"` | `deployment.environment.name` nếu có | Không copy tên label mà không kiểm tra |
| Pod | `pod="checkout-a"` | `pod="checkout-a"` nếu là stream label | resource/container attributes tùy instrument | Chỉ truyền khi nguồn đích biết field |
| Route | `route="/api/pay"` (đã chuẩn hóa) | Log JSON `http.route` | span attribute `http.route` nếu có | Kiểm tra kiểu field, cardinality và escaping |
| Trace ID | Exemplar label hoặc log field | `trace_id` trong record | Trace ID để mở trace | Chỉ liên kết khi ID hợp lệ, có trace tương ứng |

Không cần mọi query chia sẻ cùng **tên field**, nhưng phải chia sẻ cùng **ngữ nghĩa giá trị và phạm vi**. Đổi display name của panel không thay tên nhãn thật trong backend.

### 13.1. Kiểm tra lọc ở dashboard đích

Với một link truyền `service=checkout`, mở Query inspector hoặc Explore ở Details:

- Query Prometheus đã chứa selector checkout thật chưa?
- Query Loki có dùng đúng stream label và escape biến chưa?
- Query Tempo có dùng đúng resource attribute và có hỗ trợ variable ở vị trí đó chưa?
- Có environment/tenant nào bị rơi khỏi filter không?
- Query result có đúng timeframe hay vô tình được override không?

**Một link có vẻ đúng URL nhưng query thực tế không lọc đúng vẫn là lỗi thiết kế.**

## 14. Thiết kế đường quay lại và tránh “lạc trong dashboard”

Luồng điều tra không chỉ là một chiều.

- **Details → Overview:** có dashboard link “Quay lại tổng quan”, giữ service/environment/time range khi cần; nếu muốn nhìn toàn hệ thống, có thể cung cấp link thứ hai “Tổng quan tất cả service” với ý nghĩa rõ.
- **Explore → Details:** khi điều tra xong một query, người dùng cần biết dashboard nào chứa toàn cảnh; có thể dùng links trong mô tả/panel hoặc điều hướng của Grafana theo tính năng hỗ trợ.
- **Tempo → Logs/metrics:** không giả định Tempo tự có link quay lại; có thể dùng trace ID/log correlation hoặc browser navigation, tùy phiên bản/plugin.

**Không tự tạo vòng lặp điều hướng khó hiểu.** Ví dụ Overview chỉ có “Details”, Details chỉ có “More Details”, không có đường quay lại, khiến người trực mất thời gian và ngữ cảnh.

### 14.1. Tránh mở quá nhiều tab không cần thiết

Một số loại link hỗ trợ tùy chọn mở trong tab mới. Hãy thống nhất:

- **Chuyển cấp dashboard trong cùng luồng**: thường điều hướng trong cùng tab dễ giữ đường đi.
- **Runbook hoặc hệ thống bên ngoài**: có thể mở tab khác để giữ Grafana trong tầm nhìn.

Quyết định dựa trên thói quen ca trực và kiểm tra UX trên nền tảng được dùng; không lạm dụng tab mới khiến sự cố cần đối chiếu bị phân tán.

## 15. No data và tình huống đường link đúng nhưng kết quả rỗng

Khi Details xuất hiện “No data”, đừng kết luận link đã sai ngay. Hãy phân loại:

| Tình huống | Cách hiểu | Cách kiểm tra |
|---|---|---|
| Variable đích không được set | URL sai `var-name` hoặc variable không tồn tại | Xem Dashboard settings/URL và dropdown |
| Variable có value nhưng query không dùng | Panel hard-code service khác | Query inspector, đối chiếu selector |
| Dashboard đích mất time range | Mốc sự cố nằm ngoài Last 1h mặc định | Đối chiếu From/To và timezone |
| Multi-value bị nội suy sai | `=` thay vì `=~` hoặc All trở thành chuỗi literal | Xem query sau interpolation |
| Nguồn thiếu nhãn/field | Loki có `app`, Prometheus có `service` | Xem label thực trong Explore |
| Loki không trả log | Không có log phù hợp, delay/drop hoặc retention | Kiểm tra selector, time, pipeline |
| Tempo không có trace ID đó | Sampling, timeout, retention hoặc ID không hợp lệ | Xem ID, nguồn liên kết và plugin |
| Không đủ quyền | Datasource/tenant/folder chặn | Kiểm tra lỗi quyền, không tìm cách vượt |
| Query đắt, bị timeout | Scope quá rộng hoặc nguồn đang quá tải | Thu hẹp time/filter, theo dõi query cost |
| Series có giá trị cũ | Reduce Last not null hoặc stale data | Kiểm tra sample time/freshness |

**No data không bằng 0% lỗi.** Nếu overview báo mất scrape mà Details không có metrics, đó có thể là **vấn đề telemetry**, không phải dấu hiệu dịch vụ đã phục hồi.

## 16. Quy trình kiểm thử liên kết theo trạng thái

### 16.1. Ma trận cần kiểm thử

| Trường hợp | Hành động | Kết quả cần có |
|---|---|---|
| Single service | Chọn `checkout/prod`, mở Dashboard link | Details chọn checkout/prod, giữ From/To |
| Table row khác | Nhấp hàng `catalog` | Details nhận catalog, **không** giữ checkout cố định |
| Multi-value | Chọn checkout và catalog | Link tổng quát xử lý hai values theo cách Grafana hỗ trợ |
| All | Chọn All | Không tự phát sinh một service literal `All` ở đích |
| Route có ký tự đặc biệt | Chọn `/api/v1/payments/{id}` | URL và selector hợp lệ, value không bị cắt |
| Event cũ | Đặt absolute range hôm trước rồi mở Details | Chi tiết vẫn nằm trong mốc sự cố |
| Timezone khác | Người khác mở link từ máy đặt UTC | Cùng timestamps tuyệt đối, giờ hiển thị được hiểu đúng |
| Mất Loki data | Metrics có lỗi nhưng logs không có | Hiện trạng thái thiếu log, không coi là 0 lỗi |
| Viewer bị hạn quyền | Mở link vào vùng không được phép | Backend từ chối đúng; không lộ dữ liệu |
| Grafana nâng cấp | Import/provision dashboard, bấm các links | Biến và time range vẫn đúng theo tính năng bản mới |

### 16.2. Quy trình debug từ Overview đến Details

```mermaid
flowchart TD
    A[Nhấp link từ Overview]
    B{Dashboard đích mở đúng?}
    C[Kiểm tra UID/slug, path,<br/>quyền và URL]
    D{Biến service/environment<br/>đúng giá trị?}
    E[Kiểm tra var-name, value vs text,<br/>field/series context, encoding]
    F{From/To đúng<br/>khoảng sự cố?}
    G[Kiểm tra Keep time range,<br/>absolute range, panel overrides]
    H{Query đích lọc đúng<br/>và có dữ liệu?}
    I[Kiểm tra nhãn nguồn, quyền,<br/>retention, ingest, sampling]
    J[Thử log → trace ID<br/>và đường quay lại]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F -->|Không| G
    F -->|Có| H
    H -->|Không| I
    H -->|Có| J
```

## 17. Hiệu năng: overview nên nhẹ, chi tiết có kiểm soát

Một luồng tốt không chỉ giúp người trực ít nhấp hơn mà còn giảm tải khi nhiều người mở tổng quan:

1. **Overview:** aggregate metrics ở backend phù hợp, số series hữu hạn, không tải log scan hoặc trace search nặng vào trang mặc định.
2. **Details:** bắt buộc filter service/environment; dùng route/pod khi cần; tránh một click tạo query toàn bộ tenant.
3. **Explore:** dùng khoảng thời gian vừa đủ, chọn source chính xác và giới hạn query theo khả năng hệ thống.
4. **Loki:** query chuỗi/labels tối ưu, tránh scan log khổng lồ do All.
5. **Tempo:** giới hạn phạm vi search và tránh suy rằng “Không thấy trace” chứng minh không có request.

Data link không làm backend tự tối ưu. Nếu Details mở với `service=All` và khoảng 30 ngày, query có thể quá tốn tài nguyên. Hãy định nghĩa giới hạn vận hành theo hệ thống và hướng dẫn người dùng điều tra theo thời gian/đối tượng có chủ đích.

## 18. Quyền truy cập, dữ liệu nhạy cảm và tính an toàn của URL

**Liên kết tương tác không thay cơ chế bảo mật.**

- **Dashboard/folder permissions** kiểm soát quyền xem/sửa dashboard.
- **Data source credentials/permissions** và quyền backend quyết định data nào người dùng được truy vấn.
- **Tenant isolation** phải được enforced tại tầng dữ liệu; `var-tenant` trong URL không phải hàng rào quyền.
- **Data links** chỉ truyền ngữ cảnh, không tự cấp quyền truy cập Tempo hoặc Loki cho người không có quyền.
- **Trường nhạy cảm** như email, access token, password, customer ID hoặc IP cá nhân không nên được nhúng trực tiếp vào URL/link nếu không có mục đích và biện pháp bảo vệ phù hợp.

### 18.1. Link tới website bên ngoài

Nếu link sang runbook, ticket hoặc hệ thống bên ngoài:

1. Chỉ dùng URL đích đáng tin cậy, có HTTPS và chính sách chia sẻ phù hợp.
2. Không cho giá trị từ log/field không tin cậy điều khiển toàn bộ domain/path của URL mà thiếu validation.
3. Không để secrets ở URL query string; chúng có thể xuất hiện trong history hoặc access logs.
4. Đảm bảo người dùng biết đây là **hệ thống bên ngoài** trước khi mở.

### 18.2. Dùng biến không có nghĩa đã escape an toàn

Giá trị service `api.v2` cần escape regex ở PromQL, nhưng khi đưa vào URL lại cần **URL-encoding**. SQL có dấu nháy riêng; TraceQL có cú pháp/attribute riêng. Formatter `:raw` không phải cách sửa mọi lỗi nội suy, và không bảo đảm chống injection.

Ưu tiên danh sách giá trị được quản lý, query ít quyền, link editor do Grafana hỗ trợ và **kiểm tra URL/query thực tế**.

## 19. Provisioning và thay đổi dashboard mà không làm đứt luồng

Khi quản lý dashboard-as-code hoặc provisioning, cần coi liên kết là **một phần của hợp đồng giữa hai dashboard**:

- **UID của dashboard đích**: link trỏ tới đúng UID/đường dẫn sau khi deploy, không phụ thuộc title đẹp hay slug thay đổi.
- **Tên variables**: `service`, `environment`, `region` ở hai đầu phải được quản lý có quy ước.
- **Định nghĩa giá trị**: service IDs/route templates không được đổi âm thầm.
- **Schema liên kết**: dashboard/panel/data link cấu hình đúng theo phiên bản Grafana mục tiêu.
- **Datasource mappings**: Prometheus/Loki/Tempo ở dev/staging/prod có UID/config khác nhau cần được triển khai có chủ đích.
- **Permissions**: link hoạt động với viewer có quyền phù hợp, chứ không chỉ với admin.
- **Thời gian**: giữ relative/absolute đúng mục tiêu và so với panel overrides.

### 19.1. Kiểm thử sau mỗi thay đổi

1. Export/lưu cấu hình qua quy trình version control được phép.
2. Review thay đổi cả **dashboard UID, variable names, link URL, source selectors và field references**.
3. Import/provision vào môi trường test đúng phiên bản; không tự sửa thêm file ngoài phạm vi của bài.
4. Nhấp đường **Overview → Details** ít nhất hai service khác nhau.
5. Thử **Back to Overview**, link Loki, Tempo khi telemetry có.
6. Thử viewer permissions, No data, Multi-value, All, timestamp hôm trước.
7. Chỉ chấp nhận khi URL, query response và time range đích đều đúng.

Không dùng link hard-code host production trên dashboard staging nếu người xem sẽ bị chuyển nhầm môi trường; dùng cơ chế nội bộ và target URL được xác minh.

## 20. Bài thực hành: dựng luồng từ SLI tới nguyên nhân

**Bối cảnh giả định:** ứng dụng có hai dịch vụ `checkout` và `catalog` ở `prod`. Prometheus xuất counter `http_requests_total`, histogram latency; Loki có log JSON chứa `service`, `level`, đôi khi `trace_id`; Tempo lưu traces. Sự cố mô phỏng xảy ra trong khoảng **10:05–10:20, ngày 08/12/2026, UTC+07:00**. Người học tạo hai dashboard và luồng điều tra trên môi trường thực hành được phép.

### Phần A — Thiết kế Overview

1. Tạo dashboard **Service Observability – Overview** với `environment` và `service` (single-select hoặc Multi-value được khai báo rõ).
2. Thêm Time series **HTTP 5xx ratio by service** từ PromQL có tử/mẫu cùng population, Unit Percent (0–1).
3. Thêm Time series throughput requests/s và Stat p95 khi có histogram phù hợp.
4. Tạo Table **Top services by HTTP 5xx ratio**, bảo đảm có field service để dùng làm data link, thêm count/denominator nếu có.
5. Đặt **một khoảng absolute** bao quanh sự cố; ghi lại From/To và timezone.

### Phần B — Thiết kế Details

6. Tạo dashboard **Service Observability – Details** có variables `service` và `environment` với values khớp Overview.
7. Thêm Time series 5xx ratio theo route, Table theo pod hoặc route và panel latency phù hợp nguồn.
8. Thêm một panel/link **Loki timeout logs** với selector dùng service và environment thật.
9. Chuẩn bị liên kết đến Tempo khi log có `trace_id` hợp lệ; kiểm tra quyền và khả năng plugin.
10. Thêm dashboard link **“Quay về tổng quan”**.

### Phần C — Nối dashboard và ngữ cảnh

11. Thêm Dashboard link **“Mở chi tiết dịch vụ”** ở Overview, bật Keep time range/current variables nếu Grafana có tùy chọn tương ứng.
12. Thêm Data link vào Table để nhấp `checkout` sẽ mở Details của checkout, nhấp `catalog` sẽ mở Details của catalog.
13. Kiểm tra URL có đúng `var-service`, `var-environment` và From/To. Không chỉ kiểm tra link có mở trang.
14. Khi link từ một điểm Time series, xác minh context series/field/point mà visualization cung cấp; không tự gán giá trị `__value.raw` là service khi điểm đó là 5xx ratio.
15. Nhấp link khi Overview có Multi-value hoặc All; phân biệt link mang tất cả giá trị với link chỉ mang row service.
16. Trở lại Overview và xác nhận ngữ cảnh vẫn có thể tái hiện.

### Phần D — Điều tra qua ba nguồn

17. Từ Overview, chọn thời điểm spike, mở Details và tìm route có 5xx ratio tăng.
18. Mở Loki logs với service/environment/time range đúng, tìm log timeout có `trace_id`.
19. Nếu có trace hợp lệ, mở Tempo Trace view; ghi span/dependency đáng chú ý, phân biệt **bằng chứng một trace** với **p95 toàn service**.
20. Nếu không có trace, phân loại nguyên nhân có thể: sampling, retention, dữ liệu thiếu, sai ID, thiếu quyền; không kết luận không có request.
21. Thử tài khoản viewer không có quyền datasource phù hợp; xác nhận link không vượt phân quyền.
22. Giả lập link chỉ truyền service mà không truyền time range; chỉ ra vì sao Details cho kết quả khác và sửa lại.

### Tiêu chí hoàn thành

| Năng lực | Bằng chứng cần trình bày |
|---|---|
| Điều hướng có chủ đích | Overview có link sang Details, Details có đường quay lại |
| Ngữ cảnh | Service, environment, From/To được truyền chính xác |
| Data link theo hàng | Nhấp checkout/catalog mở đúng service, không hard-code |
| Time range | Sự cố cũ giữ khoảng absolute qua chuyển dashboard |
| Query của đích | Details thực sự lọc theo variables nhận được |
| Multi-signal | Có đường Metrics → Loki → Tempo theo telemetry thật |
| Thiếu dữ liệu | Biết phân biệt No data với 0 lỗi, sampling và quyền |
| An toàn | Không đưa secrets vào URL; backend vẫn áp phân quyền |
| Provisioning | UID/variable names/links được kiểm thử sau triển khai |

## 21. Câu hỏi tự kiểm tra kiến thức

1. Tại sao một Dashboard link “Mở chi tiết” cần truyền **cả time range**, không chỉ service?
2. Panel link và Data link khác nhau thế nào khi người dùng muốn chọn **một hàng service cụ thể**?
3. Trong Table, nhấp ô `error_ratio=0.032` thì `__value.raw` là gì? Vì sao không thể dùng nó thay cho service?
4. Nếu Overview có biến `service` nhưng Details dùng biến `app`, cần thay đổi phần nào trong link?
5. Vì sao `from/to` cho sự cố hôm trước nên được cố định khi ghi postmortem?
6. Một data link truyền đúng `service=checkout` nhưng query của Details hard-code catalog. Đây là lỗi ở đâu?
7. `__all_variables` và `__url_time_range` phục vụ hai loại ngữ cảnh khác nhau như thế nào?
8. Vì sao không nên tự chèn thêm dấu `?` nếu biểu thức time range đã mang dấu này?
9. Khi một service có ký tự `&`, cần lưu ý gì khi truyền giá trị qua URL?
10. Vì sao `var-environment=prod` không tự cấp quyền xem metrics production?
11. Tại sao một log có trace ID không bảo đảm trace tương ứng còn tìm được trong Tempo?
12. Khi nhìn một trace chậm, tại sao không thể khẳng định p95 của toàn bộ checkout đã tăng đúng bằng duration của trace đó?
13. Một link dùng đúng UID nhưng chuyển sang dashboard khác phiên bản rồi không hoạt động. Cần kiểm tra những gì?
14. Khi người trực báo “link mở Details nhưng không có dữ liệu”, thứ tự chẩn đoán nên bắt đầu từ đâu?

**Gợi ý:** (1) để giữ mốc sự cố; (2) Data link có row/point context, Panel link thường là đường chung; (3) 0.032, không phải checkout; (4) tên `var-app` hoặc chuẩn hóa variable đích; (5) tái hiện cùng sự kiện; (6) query đích; (7) variables và thời gian; (8) tránh `??from...`; (9) URL-encode; (10) quyền backend độc lập; (11) sampling/retention/ID/quyền; (12) khác population và thống kê; (13) schema, UID, variables, plugins, permissions; (14) URL đích → biến → thời gian → query → quyền/telemetry.

## 22. Ghi nhớ

**Tạo luồng đi từ tổng quan đến dashboard chi tiết** là thiết kế một hành trình điều tra có bối cảnh, không chỉ đặt nút mở trang. Overview giúp nhận biết **dịch vụ nào, lúc nào có bất thường**; Details giúp phân rã theo **route/pod/dependency**; Explore và Loki/Tempo giúp đi tới **log/trace cụ thể**. Chọn **Dashboard link** cho điều hướng chung, **Panel link** cho hành động gắn với panel, **Data link** khi mục tiêu phụ thuộc một hàng/điểm dữ liệu và liên kết chuyên biệt khi có **trace ID/exemplar**. Giữ đúng **value của service, environment, time range, timezone và quyền**, kiểm tra biến sau nội suy, tránh No data bị hiểu là khỏe và luôn có đường quay lại. Khi quản lý dashboard bằng provisioning, coi UID, variable names, time semantics và link configuration là **hợp đồng cần được kiểm thử**, để một cú nhấp từ SLI thực sự đưa người trực đến bằng chứng liên quan.
