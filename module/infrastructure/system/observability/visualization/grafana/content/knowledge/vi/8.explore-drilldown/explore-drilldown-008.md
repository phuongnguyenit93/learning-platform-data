# Kiểm tra điều kiện phiên bản, plugin và nguồn dữ liệu của từng Drilldown

> **Chương:** Explore và Drilldown  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Kiểm tra khả năng sử dụng các trải nghiệm Metrics Drilldown, Logs Drilldown và Traces Drilldown trong Grafana khi làm việc với Prometheus, Loki, Tempo hoặc nguồn tương thích. Nội dung kết nối Explore, dashboard panels, variables, transformations, data links, quyền truy cập và provisioning để người học có thể đi từ tín hiệu bất thường đến bằng chứng điều tra.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **Drilldown app**, **Explore**, **panel data link** và **tương quan giữa các datasource**, tránh coi chúng là một tính năng.
2. Nêu ba điều kiện tối thiểu để một Drilldown hoạt động: **Grafana tương thích**, **ứng dụng/plugin phù hợp có thể sử dụng**, **datasource và dữ liệu thực đáp ứng yêu cầu**.
3. Lập bảng kiểm tra riêng cho **Metrics Drilldown**, **Logs Drilldown** và **Traces Drilldown**, đồng thời nhận biết Profiles Drilldown là trường hợp mở rộng.
4. Tìm thông tin phiên bản Grafana, phiên bản plugin, trạng thái cài đặt/kích hoạt, kiểu datasource, URL/backend và quyền sử dụng.
5. Phân biệt **ứng dụng không xuất hiện**, **ứng dụng mở được nhưng không có datasource**, **datasource kết nối được nhưng không có dữ liệu** và **tính năng nâng cao chưa được backend hỗ trợ**.
6. Kiểm thử chức năng cơ bản bằng PromQL, LogQL, TraceQL trong Explore trước khi đánh giá hành vi của giao diện Drilldown.
7. Ghi nhận kết quả kiểm tra bằng chứng rõ ràng mà không suy đoán số phiên bản tối thiểu áp dụng cho mọi bản phát hành.

**Câu hỏi trung tâm:** “Tính năng Drilldown này cần bản Grafana nào, ứng dụng nào, nguồn dữ liệu nào và loại bằng chứng nào để biết nó thực sự chạy được trong môi trường hiện tại?”

## 2. Phân biệt bốn khái niệm trước khi kiểm tra

Từ “drilldown” được dùng theo cả nghĩa **thao tác đi sâu vào dữ liệu** và tên **ứng dụng chuyên biệt** trong hệ sinh thái Grafana. Phải xác định người dùng muốn khả năng nào.

| Khái niệm | Chức năng chính | Phụ thuộc đáng chú ý | Ví dụ |
|---|---|---|---|
| **Explore** | Viết, chạy và kiểm tra query đối với datasource | Datasource được cấu hình và có quyền truy vấn | Chạy PromQL, LogQL hoặc TraceQL |
| **Drilldown app** | Trải nghiệm điều tra có giao diện chuyên biệt theo một loại tín hiệu | Phiên bản Grafana, app/plugin, datasource tương thích và dữ liệu | Metrics Drilldown, Logs Drilldown, Traces Drilldown |
| **Panel data link / dashboard link** | Chuyển từ panel hoặc bảng sang dashboard, Explore hay URL có ngữ cảnh | Cấu hình link, biến, time range, quyền đích | Từ panel lỗi mở Explore Loki với service và khoảng thời gian |
| **Correlation / liên kết tín hiệu** | Liên hệ metrics, logs, traces qua nhãn, metadata, trace ID hoặc cơ chế tương ứng | Instrumentation nhất quán, datasource và liên kết được cấu hình | Từ log chứa trace_id mở trace trong Tempo |

**Có Explore không đồng nghĩa có Drilldown app.** Một triển khai Grafana có thể dùng Explore truy vấn Prometheus, Loki, Tempo nhưng không có giao diện Drilldown chuyên biệt. Ngược lại, một ứng dụng Drilldown có thể xuất hiện trong menu nhưng chưa truy vấn được gì vì thiếu datasource hoặc thiếu telemetry.

**Có data link không đồng nghĩa cài Drilldown app.** Data link do người thiết kế dashboard cấu hình có thể điều hướng tới Explore hoặc một trang khác mà không cần ứng dụng Drilldown được cài đặt.

### 2.1. Sơ đồ các đường điều tra

~~~mermaid
flowchart TD
    A["Dashboard: 5xx tăng"] --> B["Inspect panel và query"]
    B --> C["Explore Prometheus"]
    B --> D["Metrics Drilldown nếu có"]
    C --> E["Khoanh thời gian, service, region"]
    D --> E
    E --> F["Explore Loki hoặc Logs Drilldown"]
    F --> G{"Log có trace_id hợp lệ?"}
    G -->|Có| H["Explore Tempo hoặc Traces Drilldown"]
    G -->|Không| I["Tìm bằng service, thời gian và dấu hiệu lỗi"]
    H --> J["Đối chiếu spans, dependency và giả thuyết"]
    I --> J
~~~

Mỗi mũi tên có thể được thực hiện thủ công hoặc thông qua data links/correlations nếu đã cấu hình. Không nên mặc định rằng một Drilldown tự tạo đầy đủ tất cả các liên kết giữa ba tín hiệu.

## 3. Ma trận điều kiện của từng Drilldown

Đây là bản đồ định hướng để bắt đầu kiểm tra. **Tên ứng dụng, cách đóng gói và danh sách phiên bản tương thích có thể thay đổi theo từng bản phát hành**, nên phải đối chiếu thông tin phiên bản của **đúng plugin đang cài** và tài liệu phát hành tương ứng.

| Drilldown | Tín hiệu | Loại nguồn dữ liệu thường cần | Điều kiện phiên bản/plugin | Kiểm thử tối thiểu |
|---|---|---|---|---|
| **Metrics Drilldown** | Metrics | Prometheus hoặc backend tương thích được phiên bản ứng dụng hỗ trợ | Grafana tương thích với phiên bản Metrics Drilldown; ứng dụng cài/được cung cấp và bật | Chọn được datasource metrics, tìm metric/labels, truy xuất chuỗi có dữ liệu |
| **Logs Drilldown** | Logs | Loki datasource và backend Loki có API/tính năng mà app sử dụng | Grafana tương thích với phiên bản Logs Drilldown; app có thể sử dụng | Chọn được Loki, xem log streams trong một khoảng có dữ liệu |
| **Traces Drilldown** | Traces | Tempo datasource với dữ liệu trace có thể tìm kiếm | Grafana tương thích với phiên bản Traces Drilldown; app hoạt động với backend Tempo | Chọn được Tempo, tìm được trace theo service/time hoặc mở trace ID đã biết |
| **Profiles Drilldown** *(mở rộng)* | Continuous profiles | Pyroscope hoặc nguồn profile mà ứng dụng hỗ trợ | Grafana và plugin Profiles Drilldown tương thích | Chọn datasource profiling và tìm được profile đã ingest |

**Phạm vi module chính:** metrics, logs, traces với Prometheus, Loki, Tempo. Profiles Drilldown được nêu để người học không nhầm mọi ứng dụng có chữ “Drilldown” đều dùng ba datasource này. Không cần cài Pyroscope để hoàn thành các bài chỉ xử lý metrics–logs–traces.

### 3.1. Ba tầng phải kiểm tra độc lập

**Tầng 1 — Grafana:** Server/frontend đang chạy bản nào? Ứng dụng yêu cầu bản Grafana tối thiểu nào? Bản Cloud, OSS, Enterprise hoặc môi trường được quản lý có giới hạn cài plugin và tính năng ra sao?

**Tầng 2 — Ứng dụng/plugin:** App cần đã được cài hoặc được phân phối sẵn, được kích hoạt khi yêu cầu, được Grafana nạp thành công và tài khoản hiện tại được phép sử dụng. Kiểm tra cả **plugin ID** và **plugin version** hiển thị trong trang quản trị, không chỉ tên mục menu.

**Tầng 3 — Datasource/backend:** Có datasource đúng loại, URL và xác thực hợp lệ, API hỗ trợ query mà ứng dụng cần, đủ quyền và có dữ liệu phù hợp. Các chế độ nâng cao đôi khi cần tính năng backend mới hơn bản tối thiểu để chạy query cơ bản.

Một tầng đạt không chứng minh hai tầng còn lại đạt.

## 4. Cách xác minh phiên bản mà không đoán số

Không có một con số “Grafana từ phiên bản X thì mọi Drilldown đều hoạt động” áp dụng vĩnh viễn cho tất cả môi trường. Tính năng có thể được phân phối qua app plugin, tích hợp sẵn ở một bản phát hành, bật theo chính sách Cloud hoặc thay đổi điều kiện trong các phiên bản mới.

### 4.1. Thu thập các phiên bản thực tế

Với quyền phù hợp:

1. Xác định **Grafana version/build** qua giao diện quản trị, thông tin hệ thống hoặc phương thức chính thức được môi trường cung cấp.
2. Mở phần quản lý **Plugins / Apps** trong Grafana; tên và đường đi menu tùy phiên bản.
3. Tìm **Metrics Drilldown**, **Logs Drilldown**, **Traces Drilldown** từng ứng dụng một.
4. Ghi **plugin ID**, **plugin version**, trạng thái đã cài/bật và thông báo lỗi tải plugin nếu có.
5. Kiểm tra thông tin **compatibility / minimum Grafana version** của đúng bản plugin và bản phát hành mà bạn định sử dụng. Với môi trường được quản lý, xem khả năng app được cấp cho tổ chức và chính sách cập nhật.
6. Kiểm tra loại và phiên bản backend thực, ví dụ Prometheus, Loki, Tempo, cùng những khả năng API mà ứng dụng yêu cầu.
7. Nếu plugin hoặc backend ở bản **preview/experimental**, xem yêu cầu feature flag, cấu hình hoặc quyền được tài liệu phiên bản đó mô tả.

**Không thay một bản plugin thành bản mới hơn chỉ vì giao diện có nút Update** khi chưa xét tương thích Grafana/backend và quy trình kiểm thử. Với môi trường nhóm, nên kiểm tra trên staging/lab trước.

### 4.2. Lệnh chỉ đọc cho Grafana phiên bản lab

Trong lab có Grafana trên máy host tại cổng 3000, một endpoint thường hữu ích là:

~~~powershell
curl.exe -fsS http://localhost:3000/api/health
~~~

Thông tin health/version mà API trả về tùy phiên bản và cấu hình; endpoint có thể cần truy cập hợp lệ hoặc bị chặn từ ngoài. Đây chỉ là **một nguồn chứng cứ**, không thay cho danh sách plugin đang cài hay phiên bản backend.

Trên một triển khai dùng HTTPS, SSO hoặc reverse proxy, hãy dùng URL nội bộ đúng với môi trường và quyền đã được cấp. **Không nhúng token truy cập thật vào tài liệu, ảnh chụp hay lệnh được chia sẻ công khai.**

### 4.3. Cách đọc thông tin plugin

Khi mở trang plugin hoặc manifest thông tin tương đương, ưu tiên ghi:

| Thuộc tính | Vì sao cần |
|---|---|
| **Tên hiển thị + plugin ID** | Tránh nhầm app Drilldown với data source plugin hoặc plugin tên gần giống |
| **Plugin version** | Định danh chính xác bản đang dùng |
| **Grafana version requirement** | Xác nhận bản plugin có thể nạp trên Grafana hiện tại |
| **Dependencies / required data sources** | Xác định loại nguồn và plugin phụ thuộc |
| **Installation/enable state** | Phân biệt “có trong catalog” với “đã sử dụng được” |
| **Release notes / feature requirements** | Một số tính năng có điều kiện cao hơn thao tác xem cơ bản |
| **Permissions / app visibility** | Tính năng có thể bị ẩn vì vai trò, tổ chức hoặc cấu hình |

Nếu không xem được thông tin do thiếu quyền, ghi **UNKNOWN — cần quản trị viên xác nhận**. Không tự suy rằng plugin bị thiếu.

## 5. Kiểm tra Metrics Drilldown

Metrics Drilldown là trải nghiệm điều tra metrics theo hướng khám phá tên metric, labels và biến động của chuỗi thời gian. Trong module này, nó thường làm việc với **Prometheus** hoặc một backend Prometheus-compatible được phiên bản ứng dụng hỗ trợ.

### 5.1. Các điều kiện tối thiểu

| Điều kiện | Cách kiểm tra | Nếu thiếu |
|---|---|---|
| Bản Grafana tương thích | Đối chiếu bản plugin và Grafana | App có thể không tải hoặc không được hỗ trợ |
| Metrics Drilldown đã được cài/cung cấp | Xem Plugins/Apps, menu, plugin ID | Không có giao diện Drilldown chuyên biệt |
| App đang hoạt động và tài khoản có quyền | Mở app, chọn datasource | App có thể bị ẩn hoặc báo thiếu quyền |
| Datasource metrics thuộc loại được hỗ trợ | Xem type và danh sách nguồn chọn trong app | App không liệt kê datasource dù Explore truy vấn được |
| Backend hỗ trợ API cần thiết | Thử metric discovery, labels, query | Không thể liệt kê/khám phá dù query đơn giản có thể chạy |
| Có metrics trong khoảng chọn | Explore cùng datasource/time range | Danh sách hoặc biểu đồ trống |

**Lưu ý nguồn tương thích:** Một hệ thống có cú pháp PromQL tương thích không nhất thiết hỗ trợ **đầy đủ API khám phá metric, nhãn hoặc metadata** mà Metrics Drilldown sử dụng. Hãy kiểm tra khả năng trên chính datasource được app chọn, không chỉ nhìn type là Prometheus.

### 5.2. Thử trong Explore trước

Nếu Prometheus đang scrape chính nó, truy vấn:

~~~promql
up{job="prometheus"}
~~~

Nếu không có nhãn job như ví dụ, thử:

~~~promql
up
~~~

Kiểm tra **time range**, series labels, sample mới và quyền datasource. Kết quả **up=1** chỉ chứng minh một target được scrape thành công, không chứng minh tất cả service ứng dụng đang khỏe.

Để thực hành kiểm tra discovery và lọc theo dịch vụ checkout, giả định có counter:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
~~~

Metric và nhãn trong ví dụ là **giả định**. Trong môi trường thật phải chọn tên metric/labels đã được phát ra. Nếu Explore chạy được nhưng Metrics Drilldown không tìm thấy metric đó, lần lượt kiểm tra **datasource app đang chọn**, thời gian, API metadata, filters và phiên bản backend/plugin.

### 5.3. Bài thử chức năng Metrics Drilldown

1. Mở Metrics Drilldown theo vị trí được cài đặt trong Grafana.
2. Chọn **đúng datasource** đã thử trong Explore.
3. Chọn khoảng thời gian biết chắc có metrics.
4. Tìm một tên metric có thật, ví dụ **up** nếu có.
5. Kiểm tra việc tìm/lọc theo nhãn đang tồn tại, chẳng hạn job hoặc service.
6. Mở chuỗi thời gian tương ứng và đối chiếu với Explore trên **cùng datasource, query/filter, time range và đơn vị**.
7. Nếu app có điều hướng sang dashboard hoặc Explore, kiểm tra ngữ cảnh được truyền đi.

**Đạt mức cơ bản:** Có thể mở app, chọn nguồn, tìm metric và xem dữ liệu đúng nguồn.

**Chưa đủ để khẳng định mọi tính năng:** Một số chức năng phân tích hoặc điều hướng nâng cao có thể cần metadata, exemplars, recording rules hay backend capability khác; chỉ đánh dấu đạt khi đã thử từng tính năng được yêu cầu.

## 6. Kiểm tra Logs Drilldown

Logs Drilldown là trải nghiệm khám phá log có giao diện chuyên biệt. Trong phạm vi module, nguồn chính là **Loki**. Một số phiên bản ứng dụng có các khả năng phân tích pattern, volume, field hoặc label tùy theo hỗ trợ của backend; không được xem chúng là mặc định của mọi cài đặt.

### 6.1. Điều kiện và bằng chứng

| Điều kiện | Kiểm tra | Giới hạn cần nhớ |
|---|---|---|
| Grafana/plugin version tương thích | Plugin info + release requirements | App có thể không xuất hiện trên bản cũ |
| Logs Drilldown được cài/đang hoạt động | Plugins/Apps và giao diện thực | Menu bị ẩn chưa chắc là chưa cài |
| Loki datasource được hỗ trợ | Datasource type/URL/organization | Một datasource chứa log từ hệ khác không tự được Logs Drilldown hỗ trợ |
| Loki API query hoạt động | Explore chạy được LogQL | Health check chưa chứng minh có log |
| Log streams có dữ liệu | Chọn time range và nhãn tồn tại | Empty results có thể do filter, retention hoặc ingestion |
| Các chức năng phân tích nâng cao | Thử từng chức năng với Loki hiện có | Có thể phụ thuộc phiên bản backend, metadata/index hoặc query features |

### 6.2. Thử LogQL đơn giản

Giả sử log stream có labels **service_name** và **env**:

~~~logql
{service_name="checkout", env="lab"}
~~~

Nếu nội dung log là JSON có trường **level**:

~~~logql
{service_name="checkout", env="lab"}
| json
| level="error"
~~~

Các labels/fields này chỉ dùng làm ví dụ; phải đối chiếu schema log của hệ thống. Đầu tiên nên thử query không lọc trường level để tránh nhầm **không có log** với **lọc quá chặt**.

Trong Explore, xác minh timestamp, nhãn stream, số dòng trả về và giới hạn query. Sau đó mở Logs Drilldown, chọn cùng Loki datasource và khoảng thời gian, tìm cùng dịch vụ và loại log.

### 6.3. Kiểm tra volume, patterns và fields

Nếu Logs Drilldown có trình bày thêm volume, patterns hoặc fields:

- **Volume:** Có thể dùng các phép tổng hợp log để mô tả lượng log theo thời gian; phải phân biệt **log entries** với **số request lỗi**.
- **Patterns:** Chức năng nhóm mẫu log có thể phụ thuộc API/khả năng phân tích của Loki tương ứng với bản ứng dụng.
- **Fields:** Phụ thuộc dữ liệu được parse/ghi dưới dạng label, structured metadata hoặc field nội dung. Không phải mọi log đều có JSON đúng schema.
- **Giới hạn:** Backend có thể trả tối đa một số dòng, giới hạn thời gian/khối lượng quét hoặc timeout. “Chỉ thấy 1.000 dòng” không chứng minh thực tế chỉ có 1.000 dòng.

Khi các tính năng nâng cao không có hoặc lỗi, phải kiểm tra **phiên bản app, Loki backend và năng lực API** riêng, thay vì kết luận toàn bộ Logs Drilldown hỏng.

### 6.4. Thử truy vết sang Tempo

Một log có **trace_id** chỉ trở thành điểm đi tới Tempo nếu:

1. Ứng dụng thực sự ghi trace ID đúng với trace đã ingest.
2. Loki/Explore có thể đọc trường đó.
3. Grafana đã có datasource Tempo và liên kết/correlation phù hợp.
4. Người xem có quyền mở datasource trace.
5. Trace còn tồn tại trong retention và được sampling giữ lại.

Nếu thiếu các điều kiện này, Logs Drilldown vẫn có thể giúp điều tra logs độc lập. **Khả năng mở trace từ log không phải điều kiện chứng minh việc đọc logs cơ bản hoạt động.**

## 7. Kiểm tra Traces Drilldown

Traces Drilldown cung cấp trải nghiệm khám phá traces/spans theo service, trạng thái, độ trễ và các thuộc tính truy vấn có sẵn. Trong phạm vi module, backend chính là **Tempo** với datasource được Grafana hỗ trợ.

### 7.1. Ba điều kiện cần tách biệt

**Tìm kiếm trace cơ bản:** Cần Tempo datasource truy vấn được, dữ liệu trace đã ingest, time range đúng, query/attribute tương thích.

**Điều tra sâu theo thuộc tính:** Cần instrumentation cung cấp các thuộc tính như **service.name**, span name, status, duration; nếu thiếu thì khả năng phân rã bị hạn chế.

**Các biểu đồ hoặc phép phân tích theo metric của trace (nếu app hỗ trợ):** Có thể cần TraceQL metrics, khả năng query backend phù hợp hoặc dữ liệu được sinh bởi hệ thống khác như metrics-generator. **Không coi những yêu cầu nâng cao là điều kiện mặc định cho việc mở một trace theo ID.**

### 7.2. Kiểm thử Tempo trong Explore

Nếu đã biết một trace ID được ingest, hãy tìm **đúng trace ID** trước. Đây là một phép thử rõ ràng về nguồn và quyền.

Có thể dùng TraceQL để tìm trace theo resource service name:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Hoặc chọn traces chậm hơn 500 mili giây, nếu bản Tempo đang dùng hỗ trợ biểu thức tương ứng:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Kết quả tùy dữ liệu thực và thời gian truy vấn. Cần kiểm tra:

- Trace ID, start time, duration và span tree có mở được không.
- Thuộc tính **resource.service.name** có thực sự tồn tại hay ứng dụng dùng schema khác.
- Endpoint query/search của Tempo có hỗ trợ tính năng phiên bản Traces Drilldown yêu cầu.
- Trace không bị loại bởi sampling/retention, giới hạn tìm kiếm hoặc query quá hẹp.

### 7.3. Kiểm tra Traces Drilldown

1. Xác nhận app có trong Plugins/Apps và tương thích Grafana.
2. Mở app, chọn **Tempo datasource** đã kiểm tra trong Explore.
3. Chọn cùng khoảng thời gian có trace được xác nhận.
4. Tìm theo service hoặc attribute đã biết.
5. Mở trace cụ thể; đối chiếu trace ID và span tree với Explore.
6. Nếu có chế độ phân tích latency/errors/service operations, xác minh nó có dữ liệu và backend hỗ trợ tính năng đó.
7. Nếu có điều hướng tới logs, kiểm tra liên kết bằng trace ID, datasource Loki và quyền tương ứng.

**Traces Drilldown không tự tạo spans.** Để có dữ liệu, ứng dụng phải được instrument và xuất qua OpenTelemetry SDK/Collector hoặc đường ingest hỗ trợ. Tempo ready chỉ có nghĩa dịch vụ có thể đã sẵn sàng; không chứng minh có trace của ứng dụng.

## 8. Profiles Drilldown: biết điều kiện nhưng giới hạn đúng phạm vi

Trong một số môi trường Grafana còn có **Profiles Drilldown**, thường liên quan đến **Pyroscope** và dữ liệu profiling.

| Câu hỏi | Kiểm tra |
|---|---|
| Có phải module đang thực hành profiles? | Module này tập trung metrics, logs, traces; profiles chỉ là phần mở rộng |
| App có sẵn và tương thích Grafana không? | Plugins/Apps + phiên bản/requirements |
| Có datasource profiling hỗ trợ không? | Kiểm tra Pyroscope/source phù hợp |
| Có profile thật đã ingest không? | Thử query hoặc giao diện profiling với khoảng có dữ liệu |
| Không có Profiles Drilldown thì sao? | Không ảnh hưởng đến việc xác minh ba ứng dụng chính |

Không dùng Tempo như datasource profiling chỉ vì Tempo cũng lưu dữ liệu liên quan tới hiệu năng. **Trace** mô tả spans của request; **profile** mô tả việc phân bổ tài nguyên hoặc hành vi runtime theo mẫu profiling.

## 9. Kiểm tra quyền: thấy app nhưng không chọn được datasource

Quyền trong Grafana có thể được áp ở nhiều tầng như tổ chức, vai trò, folder/dashboard, datasource, plugin hoặc policies theo từng edition.

| Triệu chứng | Kiểm tra |
|---|---|
| Người A thấy Drilldown, người B không thấy | Tài khoản, organization, app visibility, vai trò và quyền |
| Mở app được nhưng danh sách datasource rỗng | Loại datasource được hỗ trợ, tổ chức hiện tại, quyền truy vấn hoặc cấu hình app |
| Datasource tồn tại nhưng chạy query bị 403 | Xác thực/ủy quyền datasource, quyền theo folder/tenant hoặc cơ chế access control |
| Query thành công khi admin nhưng lỗi với Viewer | Permission/RBAC, quyền datasource và quy tắc tenant |
| Drilldown mở được nhưng link tới Tempo lỗi | Quyền Tempo, URL/UID link, trace_id hoặc time range |
| Không có quyền cài plugin | Chính sách tổ chức; cần người quản trị thực hiện qua quy trình được duyệt |

**Không sửa quyền bằng cách cấp Admin cho tất cả người học.** Phân biệt quyền xem/query dữ liệu với quyền quản trị plugin. Khi thiếu quyền kiểm tra, ghi **BLOCKED_BY_PERMISSION** và gửi người quản trị bằng chứng cụ thể.

Dữ liệu logs/traces có thể chứa thông tin nhạy cảm. Không sao chép token, mật khẩu, payload nhạy cảm hoặc truy vấn chứa bí mật vào báo cáo bài lab.

## 10. Đánh giá theo bốn mức thay vì chỉ “có/không”

Tính năng Drilldown có thể hoạt động một phần. Chia trạng thái thành bốn mức kiểm chứng sẽ giúp khắc phục đúng tầng:

| Mức | Điều kiện đạt | Ví dụ |
|---|---|---|
| **L0 — Có ứng dụng** | App đã cài/bật và mở được bằng tài khoản đang dùng | Menu Logs Drilldown mở trang |
| **L1 — Chọn được nguồn** | App thấy datasource tương thích và truy vấn được API cơ bản | Chọn Loki datasource, không gặp lỗi kết nối |
| **L2 — Khám phá được dữ liệu** | Xem metric/log/trace đã biết trên khoảng đúng | Logs Drilldown tìm thấy bản ghi checkout |
| **L3 — Đi sâu và liên kết được** | Filter, breakdown, tính năng nâng cao/điều hướng cần thiết hoạt động | Từ log mở trace tương ứng và trở lại ngữ cảnh lỗi |

**L3 không tự động đạt khi L2 đạt.** Khả năng điều hướng metrics–logs–traces thường còn yêu cầu correlation/data link, labels, trace ID, time range và quyền. Với use case chỉ xem logs, yêu cầu L2 có thể đủ; với use case incident đa tín hiệu, cần kiểm tra L3.

### 10.1. Bảng trạng thái nên dùng

| Trạng thái | Khi dùng |
|---|---|
| **PASS** | Đã trực tiếp kiểm tra đúng điều kiện và có kết quả mong đợi |
| **FAIL** | Đã kiểm tra, có bằng chứng điều kiện không đạt |
| **BLOCKED** | Thiếu quyền, môi trường không cho truy cập hoặc có dependency chưa sẵn sàng |
| **NOT_APPLICABLE** | Điều kiện không cần cho bài học hoặc chức năng đang xét |
| **UNKNOWN** | Chưa có bằng chứng; cần kiểm tra thêm |

Không đánh dấu PASS chỉ vì app có trong catalog. Không ghi FAIL cho việc không thấy log khi chưa biết có log nào được ingest trong time range.

## 11. Quy trình kiểm tra từng Drilldown từ đầu đến cuối

Một quy trình lặp lại được cho tất cả môi trường:

~~~mermaid
flowchart TD
    A["Ghi phiên bản Grafana và vai trò hiện tại"] --> B{"Drilldown app tương thích, cài và bật?"}
    B -->|Không| C["Xác định thiếu version/plugin/enable/permission"]
    B -->|Có| D{"Chọn được datasource đúng loại?"}
    D -->|Không| E["Kiểm tra plugin type, org, quyền và cấu hình nguồn"]
    D -->|Có| F{"Explore query cơ bản có dữ liệu?"}
    F -->|Không| G["Kiểm tra endpoint, time range, ingestion, labels, backend"]
    F -->|Có| H{"Drilldown khám phá đúng dữ liệu?"}
    H -->|Không| I["Kiểm tra plugin/backend compatibility và chức năng API"]
    H -->|Có| J["Thử filter, breakdown và data links cần thiết"]
    J --> K["Lưu bằng chứng + mức L0-L3"]
~~~

### 11.1. Preflight theo thứ tự

**A. Xác nhận môi trường**

Ghi Grafana URL, edition/kiểu triển khai nếu biết, version/build, tổ chức hiện hành và vai trò tài khoản. Nếu môi trường là Grafana Cloud hoặc dịch vụ do nhà cung cấp quản lý, ghi các hạn chế tự cài plugin và nguồn dữ liệu.

**B. Kiểm tra plugin**

Mỗi loại Drilldown cần một dòng riêng: tên hiển thị, ID, version, trạng thái installed/enabled, minimum Grafana requirement theo plugin hiện có và khả năng truy cập từ tài khoản.

**C. Kiểm tra datasource**

Xác nhận type là Prometheus/Loki/Tempo hoặc tương thích chính thức của bản app, URL endpoint, auth, trạng thái query và UID. Datasource đặt tên “Production” chưa đủ bằng chứng nó thực sự trỏ production.

**D. Kiểm tra dữ liệu trong Explore**

Chọn chính datasource đã xác nhận. Dùng một query có mẫu thực và khoảng thời gian biết chắc có dữ liệu. Phân biệt query **No data**, backend error, permission denied và không có đối tượng phát telemetry.

**E. Kiểm tra Drilldown**

Chọn cùng datasource và khoảng; thử chức năng tìm metric/label, log stream hoặc trace. Nếu sai khác với Explore, ghi chính xác thao tác, query/filter, thời gian và phản hồi.

**F. Kiểm tra liên kết**

Khi mục tiêu học tập cần điều tra đa tín hiệu, thử data link từ panel sang Explore, từ log có trace ID sang Tempo và ngược lại nếu cấu hình hỗ trợ. Không coi một link 404 là lỗi của toàn bộ datasource.

## 12. Phiếu kiểm tra thực tế cho mỗi ứng dụng

Mẫu này có thể dùng trong báo cáo lab hoặc checklist triển khai. Các giá trị cụ thể phải được thu thập từ môi trường thực tế.

| Trường | Metrics Drilldown | Logs Drilldown | Traces Drilldown |
|---|---|---|---|
| Grafana version | Ghi version thực | Cùng Grafana | Cùng Grafana |
| App/plugin ID & version | Ghi theo Plugins | Ghi theo Plugins | Ghi theo Plugins |
| App tương thích với Grafana? | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN |
| App installed/enabled? | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN |
| Tài khoản có quyền mở? | PASS/BLOCKED | PASS/BLOCKED | PASS/BLOCKED |
| Datasource name & UID | Prometheus / UID thực | Loki / UID thực | Tempo / UID thực |
| Backend version/capability | Query/metric metadata | LogQL/pattern/fields tùy tính năng | TraceQL/search/metrics tùy tính năng |
| Query Explore đã dùng | PromQL cụ thể | LogQL cụ thể | TraceQL/trace ID cụ thể |
| Time range | Ghi khoảng đã thử | Ghi khoảng đã thử | Ghi khoảng đã thử |
| Kết quả Explore | Có series hay lỗi | Có logs hay lỗi | Có traces hay lỗi |
| Kết quả Drilldown | Metric/labels có dữ liệu? | Log/filter có dữ liệu? | Trace/span có dữ liệu? |
| Liên kết nâng cao | Nếu cần | Mở được trace? | Mở được log? |
| Mức đạt | L0/L1/L2/L3 | L0/L1/L2/L3 | L0/L1/L2/L3 |
| Hạn chế còn lại | Ghi cụ thể | Ghi cụ thể | Ghi cụ thể |

**Cần có bằng chứng:** screenshot hoặc mô tả điều hướng, plugin version, datasource UID, khoảng query, query kết quả và lỗi chính xác (đã ẩn thông tin nhạy cảm). Không lấy một bức ảnh menu làm bằng chứng dữ liệu đã hoạt động.

## 13. Lab thực hành: kiểm tra ba ứng dụng với một dịch vụ checkout

### 13.1. Điều kiện đầu vào

Giả sử lab có:

- Grafana đang hoạt động, người học được cấp quyền xem hoặc query cần thiết.
- Prometheus đã thu thập metric tự thân; có thể đã có request metrics của demo checkout.
- Loki và Tempo datasource đã được cấu hình hoặc có thể được người quản trị tạo.
- Nếu muốn kiểm tra logs/traces thật, phải có ứng dụng hoặc fixture đã gửi dữ liệu vào Loki/Tempo.
- Apps Drilldown có thể được cài sẵn, thiếu hoặc bị hạn chế theo môi trường; **đó là chính đối tượng cần kiểm chứng**.

**Không giả định** tất cả app đã sẵn sàng. Bài lab chấp nhận kết quả BLOCKED/NOT_APPLICABLE nếu có bằng chứng rõ và mô tả điều kiện cần bổ sung.

### 13.2. Bước 1 — Lập inventory

Mở phần quản lý ứng dụng/plugin trong Grafana với quyền hiện có. Ghi:

- Grafana version.
- Metrics, Logs, Traces Drilldown: hiện có/không hiện, plugin ID, plugin version và trạng thái.
- Datasource Prometheus/Loki/Tempo đang có: UID, type, mô tả URL/backend khi được phép xem.
- Vai trò và những hạn chế quyền quản trị hoặc truy vấn.

Nếu không xem được thông tin version/plugin do quyền hạn, đánh dấu **UNKNOWN/BLOCKED** và nhờ người quản trị xác minh qua kênh được cấp. Không nâng quyền chỉ để hoàn tất bài học.

### 13.3. Bước 2 — Thử Metrics Drilldown

Trong Explore, chạy query:

~~~promql
up
~~~

Nếu có series, chọn một job thật sự tồn tại và ghi time range. Mở Metrics Drilldown, chọn cùng datasource và thử tìm metric **up**; kiểm tra nhãn job/instance, biểu đồ và khoảng thời gian.

Nếu Metrics Drilldown không hiện trong menu, kết quả nên là **L0 chưa đạt** với lý do đang xác minh: thiếu app, chưa bật, phiên bản hoặc quyền. **Không kết luận Prometheus hỏng** vì Explore vẫn có thể query hoạt động.

### 13.4. Bước 3 — Thử Logs Drilldown

Trong Explore Loki, chọn một stream có log thật. Nếu hệ thống có labels minh họa:

~~~logql
{service_name="checkout", env="lab"}
~~~

Chọn time range bao phủ một log đã biết. Sau đó mở Logs Drilldown, cùng datasource, tìm stream/service đó và so timestamp/dòng log. Nếu có phân tích volume/pattern/field, kiểm tra riêng khả năng hỗ trợ của backend và kết quả.

Nếu Loki query thành công nhưng Logs Drilldown không tìm đúng log, kiểm tra **datasource đang chọn, labels, filters, time range** trước khi quy lỗi plugin.

### 13.5. Bước 4 — Thử Traces Drilldown

Trong Explore Tempo, mở một trace ID đã biết từ ứng dụng/fixture; nếu cần tìm kiếm, dùng:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Chọn time range có trace. Mở Traces Drilldown, chọn cùng Tempo datasource và kiểm tra tìm được trace, spans, duration cùng thông tin service.

Nếu Tempo có thể mở trace theo ID nhưng Drilldown không chạy phần phân tích nâng cao, xem phiên bản Traces Drilldown/Tempo và khả năng TraceQL/search/metrics liên quan. **Không suy rằng trace ID không tồn tại** chỉ vì một biểu đồ phụ không hiển thị.

### 13.6. Bước 5 — Kiểm tra liên kết tín hiệu

Nếu lab có dashboard checkout, thử:

1. Từ panel 5xx metrics đi tới khoảng lỗi trong Explore hoặc Drilldown, giữ **time range, service, environment**.
2. Mở logs cùng khoảng thời gian để xem thông điệp lỗi.
3. Nếu logs có **trace_id** và Tempo đã nhận trace, theo link/correlation để mở spans.
4. Ghi điểm nào được chuyển tự động và điểm nào người dùng phải tự chọn.
5. Kiểm tra quyền người xem đích khi chuyển giữa các datasource.

Nếu chưa cấu hình correlation, có thể tìm trace thủ công; ghi rõ **L2 đạt nhưng L3 chưa đạt** theo tiêu chí bài lab, thay vì báo toàn bộ Drilldown lỗi.

### 13.7. Tiêu chí nghiệm thu

Bài lab đạt khi người học có thể giải thích, với từng app:

- Phiên bản Grafana và phiên bản plugin nào đã được kiểm tra.
- Datasource nào được chọn và backend có loại query/dữ liệu gì.
- Kết quả **Explore** và **Drilldown** có khớp trên cùng time range hay không.
- Những chức năng chưa có do version/plugin, permission, backend capability hay telemetry.
- Nếu thiếu một dependency, cách xử lý chính xác ở tầng đó và ai chịu trách nhiệm.
- Đã phân biệt “không có dữ liệu” với “không hỗ trợ tính năng” hay chưa.

**Không cần cài thêm ứng dụng trong lúc kiểm tra** nếu quyền và phạm vi lab không cho phép; quan trọng là xác minh đúng điều kiện và ghi lý do chưa đạt.

## 14. Chẩn đoán triệu chứng theo tầng

| Triệu chứng | Tầng đáng kiểm tra đầu tiên | Cách khoanh vùng |
|---|---|---|
| Không có mục Metrics Drilldown | Grafana/plugin/permission | Xem catalog, installed/enabled, version requirement, org/role |
| Mở Logs Drilldown báo plugin lỗi | Plugin/Grafana compatibility | Ghi lỗi UI/plugin, xem plugin version và Grafana version |
| App mở nhưng không liệt kê datasource | Datasource compatibility/quyền | Xem type/UID, tổ chức, quyền, khả năng plugin hỗ trợ |
| Prometheus Explore chạy, Metrics Drilldown không tìm metric | API metadata/plugin filters | Cùng datasource/time range, kiểm tra metric discovery/labels |
| Logs Drilldown trống, Loki Explore cũng trống | Ingestion/retention/filter/time | Xác minh log stream thật, timestamp, agent và query |
| Loki Explore có log nhưng Drilldown không thấy | Filter/labels/query mode/plugin capability | So datasource, labels, thời gian, chức năng nâng cao |
| Tempo có trace ID nhưng Traces Drilldown không có kết quả | TraceQL search/attributes/plugin version | Thử trace ID, tìm theo service/time, kiểm tra search API |
| Traces Drilldown xem span được nhưng biểu đồ nâng cao trống | Backend feature/telemetry | Kiểm tra TraceQL metrics và dependency tương ứng |
| Logs có trace_id nhưng link không mở Tempo | Correlation/data link/quyền | Kiểm tra ID, UID datasource, URL, quyền và retention |
| Người quản trị dùng được, Viewer không dùng được | Quyền/RBAC/organization | So chính xác cùng datasource, app và vai trò |
| Nâng plugin rồi lỗi | Version compatibility/caching/config | Đối chiếu release notes, yêu cầu phiên bản, log và quy trình rollback |
| App chạy chậm khi chọn 30 ngày | Query range/backend limits | Thu hẹp range, giảm nhãn, kiểm tra query cost, timeout, retention |

**Nguyên tắc chẩn đoán:** Đưa ra một giả thuyết cho từng tầng và chọn phép thử có thể loại trừ nó. Không “sửa” bằng cách thay tất cả phiên bản, datasource và quyền cùng lúc vì sẽ khó biết nguyên nhân.

## 15. Tình huống: Grafana truy vấn được Loki nhưng không thấy Logs Drilldown

Một nhóm đã provision Loki datasource thành công. Trong Explore, log của checkout xuất hiện, nhưng người học không thấy ứng dụng Logs Drilldown.

**Dữ kiện đã có:**

- Loki datasource hoạt động cho query LogQL trong Explore.
- Có log thực ở khoảng thời gian đã thử.
- Chưa có bằng chứng về việc ứng dụng Logs Drilldown đã được cài, bật, tương thích hay tài khoản có quyền mở.

**Quy trình hợp lý:**

1. Kiểm tra **Grafana version/build** và cách triển khai (Cloud hoặc self-hosted).
2. Tìm **Logs Drilldown** trong danh sách plugin/app đang cài hoặc được cung cấp.
3. Đối chiếu **plugin version** và yêu cầu tương thích với Grafana.
4. Kiểm tra app đang enabled và người xem có quyền/đúng organization.
5. Nếu đã có app, mở và chọn **chính Loki datasource** vừa kiểm tra trong Explore.
6. Nếu giao diện hoạt động, kiểm tra tiếp tính năng volume/pattern/field theo phiên bản backend; không coi đó là điều kiện cần của truy vấn logs cơ bản.

**Kết luận hợp lệ:** “Đường truy vấn Loki trong Explore đã hoạt động; trạng thái Logs Drilldown chưa được xác minh vì thiếu thông tin plugin/permission.” Không kết luận “Loki lỗi” hoặc “Grafana không hỗ trợ logs” từ việc thiếu một mục menu.

### 15.1. Tình huống tiếp theo: mở được app nhưng không thấy log checkout

Giờ app đã hiển thị. Cần kiểm tra tiếp time range, nhãn stream, datasource UID, query filters, quyền tenant, retention và việc ingestion có đang diễn ra. Nếu Explore Loki có log trên đúng thời gian mà app không thấy, hãy kiểm tra sự khác biệt của **UI filters, backend API hoặc plugin compatibility**.

Một thay đổi plugin version có thể giải quyết một incompatibility được xác nhận, nhưng cần dựa trên release notes và phép thử, không phải bước đầu tiên khi có log trống.

## 16. Khi nào cần nâng cấp và khi nào nên tiếp tục dùng Explore?

### 16.1. Quyết định nâng cấp dựa trên năng lực cụ thể

Cần nâng cấp hoặc cài plugin khi:

1. Tính năng yêu cầu thực sự không tồn tại trong phiên bản hiện có.
2. Có bản tương thích đã được tài liệu plugin xác nhận.
3. Nguồn dữ liệu và backend hỗ trợ API cần dùng.
4. Nhóm có quyền/quy trình triển khai, kiểm thử và rollback.
5. Có bộ kiểm tra sau thay đổi: app load, datasource, query, links và quyền.

Nếu chỉ cần điều tra một incident cụ thể, **Explore với query trực tiếp** có thể vẫn đáp ứng công việc trong khi chờ môi trường được cập nhật. Ghi rõ chức năng Drilldown chuyên biệt chưa khả dụng, nhưng không vì vậy mà dừng toàn bộ quy trình điều tra có bằng chứng.

### 16.2. Không nâng cấp backend chỉ để che lỗi cấu hình

Ví dụ:

- Loki có sẵn logs và LogQL chạy tốt, nhưng Logs Drilldown chọn sai datasource: sửa lựa chọn nguồn trước.
- Tempo không có trace vì SDK chưa xuất spans: nâng plugin không tạo trace.
- Viewer bị từ chối quyền mở datasource: cập nhật phiên bản không thay thế việc cấp quyền đúng.
- Metrics Drilldown thiếu labels cần thiết do instrumentation không có: nâng Grafana không bổ sung labels đã không được phát.

Bảo trì hiệu quả là xác định **điều kiện nào thiếu**, sửa tại đúng tầng và kiểm chứng lại.

## 17. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| “Grafana có Explore nên mọi Drilldown đều có” | Drilldown app có điều kiện phiên bản/cài đặt riêng | Kiểm tra từng app |
| “Grafana mới nhất luôn đủ” | Plugin/backend vẫn có compatibility và permissions | Xác minh cả ba tầng |
| “Có plugin trong catalog nghĩa là đã bật” | Catalog khác trạng thái installed/enabled | Mở Plugins/Apps và thử app |
| “Nguồn nào nói Prometheus API đều chạy Metrics Drilldown” | Một số API metadata/discovery có thể không đầy đủ | Thử trên backend cụ thể |
| “Loki datasource healthy nghĩa là Logs Drilldown có dữ liệu” | Health không chứng minh có log | Query log stream có timestamp thực |
| “Tempo ready là có traces” | Cần ingest SDK/Collector và sampling phù hợp | Tìm trace ID đã biết |
| “Không có Traces Drilldown thì không thể đọc trace” | Explore Tempo có thể đọc trace độc lập | Dùng Explore khi plugin thiếu |
| “Metrics Drilldown tự làm tương quan logs/traces” | Cần links/correlation, labels, trace ID | Kiểm tra L3 riêng |
| “App không xuất hiện chắc chắn do bản Grafana cũ” | Còn khả năng permission, chưa cài/bật | Thu thập phiên bản và trạng thái thật |
| “Chức năng pattern/TraceQL metrics thiếu thì toàn bộ app lỗi” | Năng lực nâng cao có dependency riêng | Tách L0–L3 và từng tính năng |
| “Thử bằng admin là đủ” | Viewer có thể không có quyền truy vấn | Kiểm tra với vai trò người dùng mục tiêu |
| “No data là lỗi plugin” | Có thể chọn sai thời gian, nhãn, retention | So query trong Explore |
| “Cập nhật tất cả plugin để sửa một link lỗi” | Link có thể sai UID, trace ID hoặc time range | Chẩn đoán link trước |
| “Có một dòng log lỗi thì chắc chắn service outage” | Log không nhất thiết đại diện request failures | Đối chiếu metrics/traffic và traces |

## 18. Bài tập tự đánh giá

### Bài tập A — Phân loại tầng bị thiếu

Cho các tình huống, hãy chỉ ra **Grafana**, **plugin**, **datasource/backend**, **dữ liệu**, **quyền** hoặc **liên kết** là tầng cần kiểm tra đầu tiên:

1. Grafana Explore PromQL trả dữ liệu, nhưng mục Metrics Drilldown không xuất hiện.
2. Logs Drilldown mở được, chọn Loki được, song log của checkout trống.
3. Tempo Explore mở trace ID thành công; Traces Drilldown báo một chức năng tổng hợp không khả dụng.
4. Log có trace_id, nhưng bấm liên kết không mở được Tempo.
5. Người quản trị thấy Traces Drilldown, Viewer không thấy.
6. Metrics Drilldown tìm được metric, nhưng không hiện mô tả/metadata hữu ích.

**Gợi ý:** (1) plugin/Grafana/quyền; (2) dữ liệu/filter/time range; (3) tính năng nâng cao/plugin/backend; (4) data link/correlation/UID/quyền; (5) quyền; (6) API metadata/instrumentation/compatibility.

### Bài tập B — Thiết lập ma trận tương thích

Giả sử lab có Grafana bản G, plugin Metrics bản M, Logs bản L, Traces bản T và backend Prometheus/P, Loki/K, Tempo/Q. Không biết các phiên bản số cụ thể.

Hãy lập bảng:

| Câu hỏi | Nguồn xác minh | Trạng thái trước khi có chứng cứ |
|---|---|---|
| M có hỗ trợ G không? | Compatibility của đúng bản plugin M | UNKNOWN |
| L hỗ trợ API của K không? | App capability/release notes và phép thử trên K | UNKNOWN |
| T tìm được trace của Q không? | Explore + Traces Drilldown trên cùng time range | UNKNOWN |
| Datasource có quyền query? | Thử bằng vai trò người học | UNKNOWN |
| L3 correlations có hoạt động? | Thử trace ID/link thực | UNKNOWN |

**Mục tiêu:** Không tự bịa một số phiên bản tối thiểu. Mọi kết luận PASS phải dựa vào môi trường thực, tài liệu yêu cầu của đúng phiên bản hoặc phép thử được ghi lại.

### Bài tập C — Bài lab khi thiếu một app

Môi trường có Prometheus, Loki và Tempo trong Explore, nhưng **không có Logs Drilldown**.

Hãy xây dựng cách vẫn điều tra incident checkout: dùng Prometheus xác định thời điểm lỗi, dùng Loki Explore tìm log trong khoảng đó, dùng trace ID/Tempo Explore tìm spans. Đồng thời lập danh sách điều kiện cần được người quản trị xác minh để có Logs Drilldown: Grafana version, app/plugin, compatibility, permission và Loki backend.

### Bài tập D — Tìm nguyên nhân log/traces trống

Logs Drilldown đã đạt L1 nhưng L2 thất bại; Traces Drilldown cũng chọn được Tempo nhưng không tìm trace.

Với mỗi bên, đề xuất ba phép kiểm tra theo thứ tự. Không được kết luận “plugin hỏng” trước khi xác minh **time range**, **datasource**, **label/attribute**, **ingestion** và **retention/sampling**.

### Bài tập E — Kiểm chứng liên kết từ log sang trace

Một log checkout có trường **trace_id**. Người học muốn bấm từ log mở đúng trace.

Hãy liệt kê điều kiện và bằng chứng: trace ID đúng chuẩn, trace thực sự được Tempo ingest, datasource Tempo UID hợp lệ, LogQL trả trường đó, Grafana data link/correlation được cấu hình, time range và quyền truy vấn đủ, trace còn retention.

**Tiêu chí đạt:** Tách rõ “Logs Drilldown xem log được” khỏi “tương quan sang trace được”; hai việc cần kiểm chứng riêng.

## 19. Checklist vận hành

- [ ] Xác định đúng đối tượng là **Drilldown app**, Explore hay panel data link.
- [ ] Ghi Grafana edition/triển khai, version/build và organization hiện tại.
- [ ] Mỗi app có plugin ID, plugin version, trạng thái installed/enabled và thông tin tương thích.
- [ ] Đã kiểm tra yêu cầu Grafana tối thiểu của chính bản plugin đang dùng.
- [ ] Đã kiểm tra tài khoản có quyền mở app và query datasource.
- [ ] Metrics Drilldown chọn được nguồn Prometheus tương thích và tìm metric đã biết.
- [ ] Logs Drilldown chọn được Loki và tìm log có timestamp được xác minh.
- [ ] Traces Drilldown chọn được Tempo và mở trace ID hoặc tìm trace có thật.
- [ ] Nếu có tính năng nâng cao, đã kiểm tra backend API/phiên bản/metadata tương ứng.
- [ ] Explore và Drilldown được so bằng cùng datasource UID, filters và time range.
- [ ] Phân biệt lỗi plugin với No data, ingestion, sampling, retention và query limit.
- [ ] Đường đi metrics → logs → traces được kiểm tra riêng khi bài học cần correlation.
- [ ] Có bản ghi L0–L3, PASS/FAIL/BLOCKED/UNKNOWN và bằng chứng cho từng trạng thái.
- [ ] Không tiết lộ secret hoặc dữ liệu nhạy cảm trong tài liệu kiểm chứng.
- [ ] Việc cài/nâng plugin hoặc backend thực hiện theo quy trình quản trị và có kiểm thử lại.

## 20. Ghi nhớ

**Một Drilldown sử dụng được cần ba điều kiện đồng thời:** phiên bản **Grafana** tương thích; **app/plugin** đã được cung cấp, kích hoạt và có quyền; **datasource/backend** phù hợp với API và dữ liệu mà ứng dụng cần. Với **Metrics Drilldown**, kiểm tra Prometheus và metric discovery; với **Logs Drilldown**, kiểm tra Loki và log streams; với **Traces Drilldown**, kiểm tra Tempo, trace search và trace ID. Những tính năng nâng cao có thể có dependency riêng.

Trước khi sửa lỗi, cần phân biệt rõ: **không có ứng dụng**, **không chọn được nguồn**, **nguồn không có dữ liệu**, hay **không chuyển được ngữ cảnh sang tín hiệu khác**. Explore là công cụ đối chiếu hữu ích để xác minh datasource. Ghi lại phiên bản thực, plugin version, datasource UID, time range, query và kết quả thử để mọi kết luận tương thích đều có căn cứ.
