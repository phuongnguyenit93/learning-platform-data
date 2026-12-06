# Lỗi định dạng, Content-Type và thương lượng giao thức khi thu thập

## Mục tiêu bài học

Một endpoint `/metrics` trả `200 OK` không có nghĩa Prometheus đã thu được metrics. Khi Prometheus scrape một exporter, nó phải **kết nối HTTP**, **thương lượng định dạng**, đọc `Content-Type`, **giải mã body** đúng kiểu và cuối cùng **ghi các samples hợp lệ** vào TSDB. Bất kỳ mắt xích nào sai đều có thể biến target thành DOWN. Đặc biệt khi nâng từ Prometheus 2.x lên 3.x, việc trước đây vẫn đọc được exporter thiếu `Content-Type` không còn là bảo đảm.

Bài **“Lỗi định dạng, Content-Type và thương lượng giao thức khi thu thập”** nằm trong chương **Xử lý sự cố** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`: thực hành vận hành Prometheus từ dữ liệu time-series, scrape, discovery/relabeling, PromQL đến recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality.

Sau bài này, người học có thể:

1. Phân biệt rõ `Accept` của request với `Content-Type` của response và hiểu vai trò của quality values `q`.
2. Đọc đúng năm giao thức scrape được cấu hình phổ biến: `PrometheusProto`, `PrometheusText0.0.4`, `PrometheusText1.0.0`, `OpenMetricsText0.0.1`, `OpenMetricsText1.0.0`.
3. Chẩn đoán thay đổi của Prometheus 3.x đối với response **không có/không parse được/không hỗ trợ Content-Type**.
4. Hiểu cấu hình `scrape_protocols` và `fallback_scrape_protocol`, kể cả điều kiện fallback không thể sửa một **body** hỏng.
5. Phân biệt lỗi HTTP/auth/proxy/redirect, lỗi giải nén, lỗi parser exposition và lỗi ingest/limits.
6. Nhận diện grammar của Prometheus text, marker `# EOF` của OpenMetrics, và protobuf **length-delimited binary**.
7. Điều tra sai khác do content negotiation, exporter/client library, TLS/Ingress, ServiceMonitor/PodMonitor và UTF-8 escaping.
8. Lặp lại request scrape bằng `curl` với `Accept`/`Accept-Encoding` gần đúng, ghi evidence mà không để lộ secrets.
9. Đọc `/api/v1/targets`, `lastError`, `up`, `scrape_samples_scraped` và Prometheus logs để xác định tầng bị lỗi.
10. Dùng `promtool check metrics`, `promtool check config` và kiểm thử HTTP header độc lập trong CI.
11. Đánh giá tác động của sample/label/body limits, native histograms và relabeling lên triệu chứng **target DOWN** hoặc **target UP nhưng no data**.
12. Vận hành runbook có canary, rollback, bản ghi thay đổi, bài tập có đáp án và checklist production.

**Phạm vi và an toàn:** Các URL và service names trong bài là ví dụ lab. Các lệnh minh họa dùng để quan sát/kiểm tra cấu hình, **không tự khởi động hoặc thay đổi Prometheus production**. Không upload nguyên response metrics chứa thông tin khách hàng/labels nhạy cảm lên nguồn công khai.

## 1. Định vị lỗi theo pipeline scrape

### 1.1. Những bước thực sự xảy ra

~~~mermaid
flowchart LR
  D["Service discovery và target relabel"] --> R["HTTP GET /metrics<br/>Accept, Accept-Encoding"]
  R --> H["Response HTTP status<br/>Content-Type/Encoding"]
  H --> F["Decompress và decode<br/>text/OpenMetrics/proto"]
  F --> P["Parser + family metadata<br/>samples và labels"]
  P --> L["Metric relabel<br/>scrape limits"]
  L --> T["TSDB append"]
  T --> Q["PromQL, rules, Grafana"]
~~~

Lỗi xuất hiện trước bước `HTTP GET` không thể được chữa bằng cách thay `Content-Type`. Lỗi ở `Content-Type`/parser cũng không được chữa bằng cách thay PromQL `rate()`. Và target `up=1` mà metric nghiệp vụ biến mất có thể là lỗi ở **metric relabeling** hoặc **query selector**, không phải HTTP.

### 1.2. Phân tầng chẩn đoán

| Tầng | Triệu chứng | Nguồn bằng chứng | Hành động đầu tiên |
|---|---|---|---|
| Discovery | Job/target không có trong Targets | Active/dropped targets, SD config | Kiểm tra selectors và target relabel |
| Network/auth | Timeout, refused, 401/403/404 | Target lastError, network/TLS logs | Kiểm listener/path/credentials |
| Protocol negotiation | `Content-Type` thiếu/không hỗ trợ | Response headers, `Accept`, lastError | Đối chiếu media type và phiên bản |
| Compression | Header `Content-Encoding` không khớp bytes | Response headers, decoder error | Sửa exporter/proxy gzip |
| Exposition parse | HELP/TYPE/labels/EOF/binary sai | Body sample, Prometheus parser logs | Sửa serializer theo format |
| Scrape limits | Body/labels/samples vượt ngưỡng | Loaded config, lastError | Kiểm cardinality/limits |
| Identity/ingest | Duplicate labels/samples, out-of-order | Parser/TSDB logs, target labels | Xác minh series identity |
| Relabel/query | `up=1` nhưng business metric rỗng | Raw body vs TSDB, rules | Xem metric relabel/PromQL |

**Quy tắc:** Thu được HTTP status 200 chỉ là một checkpoint. Target scrape thành công còn đòi body và cách diễn giải tương thích; business metric đúng còn đòi schema/meaning/query.

### 1.3. Đừng nhầm bốn kiểu “fallback”

Một số từ nghe giống nhau nhưng khác tầng:

- **HTTP redirect**: `301/302/307/308` đưa request sang một URL khác; có thể dẫn tới login HTML và làm hỏng scrape.
- **Scrape protocol negotiation**: Prometheus nêu các định dạng nó thích trong `Accept`; exporter chọn một định dạng được hỗ trợ.
- **`fallback_scrape_protocol`**: chỉ định parser fallback nếu response `Content-Type` trống, không parse được hoặc không hợp lệ theo docs.
- **Grafana/PromQL no-data handling**: quyết định cách hiển thị no-data, không đổi request đến exporter.

Đừng dùng một cấu hình từ tầng khác để che lỗi chưa được định vị.

### 1.4. Ví dụ incident có ba nguyên nhân khác nhau

Trường hợp A:

~~~text
GET /metrics -> HTTP 401
~~~

Đây là auth/access; chưa có body metrics để parse.

Trường hợp B:

~~~text
GET /metrics -> HTTP 200
Content-Type: text/html
Body: <html>Sign in</html>
~~~

Đây thường là proxy/auth redirect hoặc handler sai; không phải một metric family bị đặt tên không đúng.

Trường hợp C:

~~~text
GET /metrics -> HTTP 200
Content-Type: text/plain;version=0.0.4

# TYPE worker_jobs_total counter
worker_jobs_total{queue="a"} 42
~~~

Response **có thể parse hợp lệ** nếu kết thúc LF và không có lỗi metadata khác. Nếu Grafana không thấy metric, ưu tiên xem relabeling/labels/time range hơn là bật fallback.

## 2. `Accept`, `Content-Type` và `Content-Encoding` đóng vai trò khác nhau

### 2.1. HTTP request: Prometheus nói mình đọc được gì

Trong lần scrape, Prometheus gửi request tương tự:

~~~http
GET /metrics HTTP/1.1
Host: exporter.internal:9102
Accept: application/openmetrics-text;version=1.0.0;escaping=allow-utf-8;q=0.5, application/openmetrics-text;version=0.0.1;q=0.4, text/plain;version=1.0.0;escaping=allow-utf-8;q=0.3, text/plain;version=0.0.4;q=0.2, */*;q=0.1
Accept-Encoding: gzip
User-Agent: Prometheus/3.x
~~~

Đây là **minh họa** cấu trúc một request được thương lượng, không phải bản sao chắc chắn các header bytes của mọi Prometheus version. Danh sách và q-values thực thay đổi theo `scrape_protocols`, native-histogram settings, exporter và các lựa chọn HTTP.

**`Accept` là điều kiện đề nghị từ client**; exporter không buộc phải trả đúng định dạng ưu tiên nhất nếu nó không hỗ trợ, nhưng phải chọn một định dạng hợp lệ/phù hợp với các kiểu được công bố. Những định dạng tên riêng trong `scrape_protocols` không phải giá trị đặt trực tiếp vào `Content-Type`.

### 2.2. HTTP response: exporter xác nhận đã phát định dạng gì

Ví dụ exporter chọn text format 0.0.4:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain;version=0.0.4; charset=utf-8

# HELP demo_requests_total Total demo requests.
# TYPE demo_requests_total counter
demo_requests_total 42
~~~

`Content-Type` là **khẳng định về format của body thực**, không đơn giản echo lại `Accept`. Nếu body là protobuf bytes mà response ghi `text/plain;version=0.0.4`, parser được chọn sai và scrape sẽ thất bại.

### 2.3. `Accept-Encoding` và `Content-Encoding` là lớp nén

~~~http
Accept-Encoding: gzip
~~~

chỉ nói client sẵn sàng nhận body nén gzip. Nếu server trả gzip, response phải mang:

~~~http
Content-Encoding: gzip
~~~

và bytes phải thật sự là gzip stream. Nếu proxy nén body nhưng không đặt `Content-Encoding`, Prometheus sẽ thử parse gzip bytes như text/protobuf. Nếu đặt `Content-Encoding: gzip` nhưng body không nén hoặc bị cắt, giải nén sẽ thất bại **trước** bước parser exposition.

`Content-Encoding` khác `Content-Type`. Lỗi nén phải sửa ở exporter/proxy/middleware, không tăng parser fallback.

### 2.4. Thứ tự ưu tiên qua quality factor `q`

Theo đặc tả negotiation, Prometheus cung cấp danh sách protocols với `q` giảm dần; exporter nên chọn định dạng nó hỗ trợ có ưu tiên cao nhất. Một exporter chỉ hiểu Prometheus text 0.0.4 vẫn có thể trả:

~~~http
Content-Type: text/plain;version=0.0.4
~~~

trong khi Prometheus đã đề nghị cả OpenMetrics. Đó **không phải lỗi** miễn server cho phép giao thức ấy và body hợp lệ.

Ngược lại, exporter tuyên bố `OpenMetrics 1.0` nhưng lại phát syntax không có `# EOF` thì không thể viện lý do “Prometheus cũng hỗ trợ text 0.0.4” để coi response hợp lệ.

### 2.5. Mẫu bảng so request và response

| HTTP phần | Ai đặt? | Ý nghĩa | Không được suy |
|---|---|---|---|
| `Accept` | Prometheus scraper | Danh sách format có thể nhận, có ưu tiên | Response luôn dùng format đầu tiên |
| `Accept-Encoding` | Prometheus scraper | Có thể nhận gzip/identity | Body chắc chắn được nén |
| `Content-Type` | Exporter/proxy response | Format body thực tế | Chỉ cần HTTP 200 là đủ |
| `Content-Encoding` | Exporter/proxy response | Cách giải nén bytes | Tương đương Content-Type |
| `Content-Length`/chunked | HTTP stack/proxy | Ranh giới body transfer | Bảo đảm body parse/EOF đúng |
| `Content-Security-Policy` | HTTP server | Chính sách browser | Có thể sửa Prometheus scrape format |
| `Authorization` | Prometheus scraper | Xác thực với target | Sửa được exporter parser |

### 2.6. Trước khi so Content-Type phải biết endpoint thật

Một exporter có nhiều HTTP handlers như:

~~~text
/               -> UI hoặc status HTML
/healthz        -> health JSON/text
/metrics        -> metrics exposition
/debug/metrics  -> debug text không dùng scrape
~~~

Nếu `metrics_path` sai, Prometheus có thể được trả `text/html` từ UI; lỗi gốc là **path/Ingress rewrite**, không phải ứng dụng không biết metrics format.

Đối chiếu `scrapeUrl` trong Targets với URL mà bạn thử bằng curl. Với Kubernetes, `localhost` trong một Pod không phải `localhost` ở Prometheus Pod khác.

## 3. Các tên giao thức scrape và media type tương ứng

### 3.1. Bảng mapping phải nhớ

| Tên trong `scrape_protocols` | `Content-Type` của response | Body | Điểm kiểm |
|---|---|---|---|
| `PrometheusProto` | `application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited` | Protobuf binary length-delimited | Decoder/schema và framing |
| `PrometheusText0.0.4` | `text/plain;version=0.0.4` | Text lines | HELP/TYPE/sample/LF |
| `PrometheusText1.0.0` | `text/plain;version=1.0.0` | Text theo version 1.0.0 | Escaping/compatibility |
| `OpenMetricsText0.0.1` | `application/openmetrics-text;version=0.0.1` | Early OpenMetrics text | Version-specific rules |
| `OpenMetricsText1.0.0` | `application/openmetrics-text;version=1.0.0` | OpenMetrics text | `# EOF`, UNIT/exemplars |

Các protocol names **case-sensitive** và thuộc cấu hình scrape; HTTP header response phải chứa MIME type phù hợp chứ không phải `Content-Type: OpenMetricsText1.0.0`.

Theo docs Prometheus latest được đối chiếu ngày 06/12/2026, danh sách cấu hình scrape thông dụng chứa năm giá trị ở bảng. OpenMetrics 2.0 có đặc tả/hướng dẫn migration mới nhưng **experimental và support theo version/feature gate**, không mặc định nằm trong danh sách default của mọi Prometheus hoặc OTel Collector distribution.

### 3.2. Prometheus text 0.0.4

Ví dụ body:

~~~text
# HELP service_requests_total Total requests since process start.
# TYPE service_requests_total counter
service_requests_total{method="GET",code="200"} 104
service_requests_total{method="POST",code="500"} 2
~~~

Các đặc điểm:

- UTF-8 text, mỗi dòng ngăn bởi `\n`; dòng cuối cũng kết thúc LF.
- Một `HELP` và một `TYPE` tối đa cho một metric family; TYPE phải đứng trước sample đầu tiên.
- Label values đặt trong dấu quote và escape `\\`, `\"`, `\n`.
- Sample value là số float hoặc các special values hợp lệ như `NaN`, `+Inf`, `-Inf`.
- Optional explicit timestamp trong text 0.0.4 là Unix **milliseconds**, khác query API epoch seconds.
- Cùng metric name + label set không nên xuất lặp trong một scrape.

### 3.3. Prometheus text 1.0.0

Không tự đồng nhất `text/plain;version=1.0.0` với `0.0.4`. Version 1.0.0 có quy tắc negotiation/escaping mới, được Prometheus hỗ trợ theo version. Khi một proxy thay `version=0.0.4` thành `version=1.0.0` mà không đổi serializer, một số constructs có thể khác nghĩa hoặc không hợp lệ.

Phải test **body thực** bằng scraper tương thích, không chỉ so `Content-Type` string với một hardcoded expected value.

### 3.4. OpenMetrics text 1.0

Ví dụ minimal:

~~~text
# TYPE service_requests counter
# HELP service_requests Total requests since process start.
service_requests_total 104
# EOF
~~~

Đoạn trên là minh họa **style của OpenMetrics Counter**: tên metadata family và tên sample có quan hệ suffix. OpenMetrics có quy ước riêng cho `_total`/TYPE, `UNIT` metadata, exemplars, created timestamps và các loại như Info/StateSet. Không copy một sample family OpenMetrics rồi gắn bừa Content-Type Prometheus text.

**Quan trọng:** OpenMetrics text 1.0 yêu cầu marker `# EOF` cuối stream, với line-ending theo spec. Một response thiếu marker hoặc thêm bytes không hợp lệ sau EOF có thể thất bại. `# EOF` **không phải yêu cầu** cho Prometheus text 0.0.4.

### 3.5. Protobuf binary length-delimited

~~~http
Content-Type: application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited
~~~

Protobuf exposition không phải JSON/`text/plain`. Body gồm chuỗi protobuf `MetricFamily` messages, mỗi message có **độ dài dạng varint** đứng trước bytes. Chỉ một blob protobuf chưa được length-prefix đúng chưa chắc là payload scrape hợp lệ.

Không pipe body protobuf vào `promtool check metrics` để phân tích như text. Dùng decoder/test phù hợp hoặc Prometheus lab scrape, cùng kiểm `Content-Type`/framing. Khi native histograms được chọn hoặc các tính năng composite samples bật, protobuf có thể là lựa chọn quan trọng trong `Accept`.

### 3.6. OpenMetrics 2.0: khác khái niệm “latest available”

Tài liệu OpenMetrics 2.0 migration hiện mô tả nó ở trạng thái **experimental/release candidate** và có thay đổi syntax/metadata. Nếu exporter phát:

~~~http
Content-Type: application/openmetrics-text;version=2.0.0
~~~

mà Prometheus/Collector receiver đang chạy **không hỗ trợ phiên bản ấy**, lỗi unsupported content type là chính đáng. Không ép fallback parse OM2 như OM1 hoặc Prometheus 0.0.4 rồi kỳ vọng giữ composite histogram/UNIT metadata.

Trước khi thử OM2, cần xác định hỗ trợ **cả exporter, scraper, parser và downstream** theo phiên bản/feature gate, và có rollback sang OM1.

## 4. Thay đổi của Prometheus 3.x: `Content-Type` nghiêm ngặt

### 4.1. Vì sao nâng cấp tạo incident?

Tài liệu migration 3.0 nêu Prometheus 2.x trong một số trường hợp **mặc định đoán Prometheus text** khi `Content-Type` thiếu hoặc sai. Từ 3.0, scraper **fail** nếu header thiếu, không parse được hoặc media type không thuộc định dạng hỗ trợ, trừ khi người vận hành cấu hình `fallback_scrape_protocol` tương ứng.

Ví dụ legacy exporter:

~~~http
HTTP/1.1 200 OK

# HELP worker_jobs_total Jobs.
# TYPE worker_jobs_total counter
worker_jobs_total 42
~~~

Body nhìn có vẻ hợp lệ. Nhưng **thiếu Content-Type** có thể làm Prometheus 3.x đánh dấu target DOWN. Đây là lỗi HTTP protocol contract, không phải PromQL.

### 4.2. Những trạng thái header khác nhau

| Response `Content-Type` | Đánh giá | Hành động |
|---|---|---|
| `text/plain;version=0.0.4` | Hợp lệ khi body đúng 0.0.4 | Parse body |
| `application/openmetrics-text;version=1.0.0` | Hợp lệ khi body OpenMetrics 1.0 | Kiểm `# EOF` |
| `application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited` | Hợp lệ khi bytes đúng protobuf | Decoder binary |
| Không có header | Lỗi theo Prometheus 3.x nếu không fallback | Sửa server/proxy |
| Header rỗng/không parse được | Lỗi nếu không fallback | Sửa serializer/header |
| `text/html` | Không phải metric exposition | Kiểm UI/login/Ingress rewrite |
| `application/json` | Không phải scrape protocol trên | Sửa handler; đừng parse JSON như metrics |
| `text/plain;version=9.9.9` | Unsupported version | Khóa version đúng |
| `application/openmetrics-text;version=2.0.0` | Chỉ dùng nếu scraper thực hỗ trợ OM2 | Xác minh experimental support |
| `text/plain;version=0.0.4` nhưng body là HTML | Header “đẹp” nhưng body sai | Sửa upstream response/auth |

**Không suy từ `HTTP 200` rằng định dạng được parse.** Đôi khi gateway tự thêm header `text/plain` cho response login HTML, khiến lỗi hiển thị giống parser issue.

### 4.3. `fallback_scrape_protocol` giải quyết trường hợp nào?

Ví dụ **biện pháp chuyển tiếp có chủ đích** cho một exporter cũ đã được xác minh body là Prometheus text 0.0.4 nhưng không gửi header:

~~~yaml
scrape_configs:
  - job_name: legacy-exporter
    metrics_path: /metrics
    scrape_protocols:
      - OpenMetricsText1.0.0
      - PrometheusText0.0.4
    fallback_scrape_protocol: PrometheusText0.0.4
    static_configs:
      - targets:
          - legacy-exporter.internal:9102
~~~

Khi `Content-Type` trống, không parse được hoặc không hợp lệ, Prometheus có thể chọn parser fallback như chỉ định. Nó **không sửa** một body có syntax lỗi và **không giúp** nếu HTTP status là 401/404 hoặc gzip bytes hỏng.

Trong ví dụ này, `legacy-exporter.internal` là hostname minh họa, không phải target production thật.

### 4.4. Tại sao không đặt fallback toàn cụm bừa bãi?

Nếu mọi job fallback sang text 0.0.4:

- Một exporter thật sự phát protobuf/OM1 nhưng bị mất header sẽ bị **đọc bằng parser sai**.
- Một reverse proxy trả HTML khi timeout/auth có thể bị coi là một lỗi parser khó hiểu, che lỗi gốc.
- Những thay đổi serializer/protocol mới có thể không được phát hiện sớm.
- Dữ liệu bị phân tích sai hoặc metadata bị mất nếu một payload “vô tình” parse được trong format khác.

Cấu hình fallback nên ở **job cụ thể**, có ticket, owner, expiry và kiểm thử body thực. Ưu tiên sửa exporter/Ingress trả `Content-Type` chuẩn, rồi xóa fallback khi đã xác minh.

### 4.5. Khi nào fallback tuyệt đối không phải lời giải?

- HTTP 401/403/404/500 hoặc redirect đến trang login.
- TCP connection refused, TLS certificate error, proxy timeout.
- Body bị cắt, thiếu LF/EOF, malformed HELP/TYPE/labels.
- Compression `Content-Encoding` không khớp bytes.
- Duplicate time series hoặc sample/label/body limits vượt ngưỡng.
- OpenMetrics 2.0 composite data bị ép về parser không tương thích.
- Metric relabeling drop business metric sau khi scrape thành công.

Những trường hợp này cần sửa **đúng tầng** thay vì dùng fallback như công tắc “accept anything”.


## 5. Một HTTP 200 có thể mang sai body: chẩn đoán proxy, redirect và middleware

### 5.1. Trường hợp: đăng nhập thay vì metrics

Một Ingress có thể áp OAuth/SSO cho toàn bộ paths, làm `GET /metrics` nhận redirect:

~~~http
HTTP/1.1 302 Found
Location: /oauth2/start?rd=%2Fmetrics
~~~

Nếu client theo redirect, response cuối có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<html><body>Please sign in</body></html>
~~~

Prometheus không thể dùng HTML làm exposition. Nguyên nhân là **identity/path policy** hoặc bearer token/Basic Auth chưa được cấu hình đúng; không phải exporter cần đổi `# TYPE`.

Kiểm tra `--location` khi dùng curl: cờ này theo redirect và có thể **che response 302 ban đầu**. Thu cả redirect chain và URL cuối. Không log cookie/Authorization header khi debug.

### 5.2. Trường hợp: frontend reverse proxy tự set header

Upstream exporter đúng:

~~~http
Content-Type: application/openmetrics-text;version=1.0.0
~~~

Nhưng proxy có middleware ghi đè:

~~~http
Content-Type: text/plain;version=0.0.4
~~~

Body vẫn chứa `# EOF`/`UNIT`/exemplars của OpenMetrics. Prometheus nhận header text 0.0.4 và chọn parser tương ứng; có thể fail hoặc bỏ metadata tùy payload/version.

**Sửa** cấu hình reverse proxy để preserve header từ upstream cho `/metrics`, hoặc cho exporter serialize theo định dạng proxy công bố. Không tạo một “Content-Type rewrite” tùy tiện không đi kèm kiểm tra body bytes.

### 5.3. Trường hợp: load balancer trả các format khác nhau

Có hai replicas của exporter:

~~~text
Replica A: Content-Type: text/plain;version=0.0.4
Replica B: Content-Type: application/openmetrics-text;version=1.0.0
~~~

Khác format **không tự là lỗi** nếu mỗi response phù hợp với `Accept` và body. Nhưng nếu hai replicas có client library/version khác và proxy route random, target có thể `up=1,0,1,0` do một replica serializer sai hoặc một format không được scraper hỗ trợ.

Đừng sửa bằng cách tăng `scrape_timeout` hay đổi `rate()`. Test **từng backend Pod/endpoint**, cùng headers Accept, so `Content-Type`/body/test count; gắn source identity cho mỗi target.

### 5.4. Trường hợp: error handler trả JSON với 200

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"error","message":"exporter dependency unavailable"}
~~~

Nếu exporter cố “graceful degradation” bằng JSON, scraper không nhận metrics. Một exporter tốt nên trả HTTP status tương ứng và exposer self-metrics/error state theo format, thay vì trả nội dung bất kỳ dưới `/metrics`.

Tránh biến **backend dependency failure** thành `HTTP 200 + empty metrics`: đây là cách che một outage, gây khó phát hiện qua `up` và no-data alerts.

### 5.5. Trường hợp: web server trả response gzip nhầm

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain;version=0.0.4
Content-Encoding: gzip
~~~

Trong trường hợp này body phải là **gzip-compressed Prometheus text**. Nếu body thực là text plain (do proxy giải nén rồi quên xóa header), decoder báo lỗi. Ngược lại, nếu body gzip nhưng không có `Content-Encoding`, parser nhìn bytes nén và có thể báo malformed exposition.

Để cô lập, thử request `Accept-Encoding: identity` và so kết quả với `--compressed`. Nếu chỉ request gzip bị lỗi, điều tra middleware compression/proxy; không đổ lỗi cho PromQL/parser ngay.

### 5.6. Trường hợp: response bị cắt

Dấu hiệu:

- `curl` báo partial file/body incomplete.
- HTTP server reset connection mid-response.
- `Content-Length` không khớp bytes.
- Chunked encoding stream bị cắt.
- OpenMetrics body không có `# EOF` ở cuối.
- Dòng Prometheus text cuối không kết thúc LF.

Một exporter tạo metrics quá lớn và bị proxy timeout có thể phát một nửa payload. Vì vậy parser error “unexpected EOF” không nhất thiết do lập trình sai grammar; có thể do **network truncation**, limit hoặc exporter bị OOM giữa serialization.

### 5.7. Trường hợp: sai metrics_path từ Kubernetes ServiceMonitor

Mô hình Kubernetes:

~~~text
App thật:
  GET :8080/metrics -> text/plain;version=0.0.4

ServiceMonitor:
  port: http
  path: /
~~~

Prometheus đến `/` và nhận HTML UI. Vì ServiceMonitor/PodMonitor có thể render `metrics_path` và scheme/port trong config, cần kiểm tra **Prometheus target.scrapeUrl thực**, không chỉ URL do developer thử trên laptop.

Sửa ở Monitor/Service port/path, có review để tránh mất targets; không rewrite `/` thành `/metrics` ở proxy theo kiểu ảnh hưởng cả ứng dụng.

### 5.8. Trường hợp: framework tạo hai Content-Type headers

Một middleware trả `Content-Type: text/plain`, ứng dụng thêm `Content-Type: application/openmetrics-text` ở header thứ hai. HTTP libraries/proxy có thể merge/choose khác nhau, khiến Prometheus không parse được hoặc dùng một loại không đúng.

Chỉ gửi **một Content-Type xác định** cho response cuối và kiểm qua đường network thật. Không phỏng đoán behavior từ logs trong application nếu proxy đã viết lại header.

### 5.9. Checklist proxy/HTTP đầu tiên

- [ ] `scrapeUrl` đúng scheme, hostname, port, path và query parameters.
- [ ] Không có redirect không mong muốn.
- [ ] HTTP status là 200 với body thực là metrics, không phải login/error page.
- [ ] Header Content-Type phù hợp body và format được hỗ trợ.
- [ ] Header Content-Encoding đúng với bytes.
- [ ] Không có reverse proxy rewrite/strip headers hay truncate body.
- [ ] Những backends sau load balancer có cùng contract.
- [ ] TLS/SNI/cert và auth identity của Prometheus khác curl laptop đã được xét.
- [ ] Raw response sample đã redact, không để lộ bearer tokens/cookies.

## 6. Lỗi parser của Prometheus text 0.0.4

### 6.1. Cách một parser đọc family

Một exporter đúng có thể trả:

~~~text
# HELP payments_total Total successful payment attempts.
# TYPE payments_total counter
payments_total{method="card",result="ok"} 32
payments_total{method="bank",result="ok"} 18
~~~

Trong một metric family:

- Tên family/metric phải hợp lệ theo **validation scheme** đang dùng.
- `# TYPE` chỉ xuất một lần và đứng trước samples của family.
- `# HELP` mô tả family, không lặp.
- Label keys không bị trùng trong một sample; values được quote/escape.
- Giá trị sample là số theo grammar.
- Dòng cuối kết thúc line feed `\n`.
- Text 0.0.4 **không yêu cầu** marker `# EOF`.
- Cùng name + label pairs không được phát nhiều samples khác nhau trong một scrape.

### 6.2. Sai: TYPE sau sample đầu tiên

~~~text
payments_total 12
# TYPE payments_total counter
~~~

Dù type trong comment có vẻ đúng, **thứ tự metadata sai**. Sửa cách exporter register/serialize family; không sửa bằng `fallback_scrape_protocol` vì parser vẫn đang đọc cùng body lỗi.

### 6.3. Sai: định nghĩa TYPE trùng hoặc HELP trùng

~~~text
# HELP queue_depth Queue depth.
# HELP queue_depth Number of jobs waiting.
# TYPE queue_depth gauge
queue_depth 5
~~~

Hai HELP là xung đột metadata. Ví dụ tương tự với hai TYPE. Một registry thông thường sẽ phát hiện duplicate definitions, nhưng custom exporters ghép strings có thể tạo ra tình huống này.

Không ghép hai endpoint `/metrics` nguyên văn vào một response rồi giữ cả hai phần metadata mà không deduplicate family và series identity.

### 6.4. Sai: label value chưa quote

~~~text
requests_total{method=GET,code="200"} 12
~~~

Đúng:

~~~text
requests_total{method="GET",code="200"} 12
~~~

Label value là chuỗi và cần quote, ngay cả khi trông như từ khóa không có khoảng trắng.

### 6.5. Sai: escape dấu quote và newline

~~~text
worker_error{message="path "/tmp/a" failed"} 1
~~~

Đúng:

~~~text
worker_error{message="path \"/tmp/a\" failed"} 1
~~~

Với newline trong giá trị, serialize thành `\n` thay vì đưa một line break thực giữa dấu quotes. Với backslash, serialize thành `\\`. Đừng tự nối strings từ HTTP request paths/exceptions; dùng client library/serializer chuẩn.

### 6.6. Sai: trùng label key hoặc series identity

~~~text
worker_jobs_total{queue="a",queue="b"} 2
~~~

Không có một giá trị duy nhất cho key `queue`.

~~~text
worker_jobs_total{queue="a",result="ok"} 10
worker_jobs_total{result="ok",queue="a"} 11
~~~

Hai dòng sau có **cùng identity** vì thứ tự labels không tạo series mới. Dù parser behavior có thể tùy phiên bản, phát duplicate sample identity vi phạm contract và có thể gây scrape/TSDB error.

### 6.7. Sai: timestamp và numeric format

~~~text
worker_jobs_total{queue="a"} "10"
~~~

Giá trị trong quotes không phải float. Cú pháp hợp lệ:

~~~text
worker_jobs_total{queue="a"} 10
~~~

Có thể có optional timestamp:

~~~text
worker_jobs_total{queue="a"} 10 1735689600000
~~~

Đơn vị timestamp trong text 0.0.4 là **Unix milliseconds**. Nếu exporter phát seconds (`1735689600`) nhưng parser hiểu ms, mẫu bị đặt sai thời gian; có thể bị ingest từ chối hoặc khiến query không thấy dữ liệu ở thời điểm mong đợi.

Không thêm timestamps tùy tiện; mặc định để Prometheus đặt scrape time thường là lựa chọn đơn giản nhất cho exporter.

### 6.8. Special float values không tự là lỗi parse

~~~text
sensor_temperature_celsius NaN
worker_division_debug +Inf
worker_negative_debug -Inf
~~~

Các giá trị này hợp lệ về cú pháp 0.0.4. Nhưng `NaN`/`±Inf` có thể là lỗi số học/semantics của hệ thống, hoặc giá trị biểu diễn một tình huống có chủ đích. Không thay bằng 0 để dashboard “ổn định” mà chưa phân biệt no-data và true zero.

### 6.9. Sai: thiếu newline cuối body

Trong text 0.0.4, **dòng cuối phải kết thúc LF**. Một số exporter thủ công dùng `strings.Join(lines, "\n")` nhưng không thêm `\n` cuối; curl vẫn in được text bình thường, nhưng parser có thể báo format error.

Kiểm bằng bytes trong CI, không chỉ nhìn terminal. Trong PowerShell/.NET, độ dài chuỗi ký tự không chứng minh có LF ở cuối; phải kiểm bytes.

### 6.10. Lỗi logic không phải lỗi format

~~~text
# HELP queue_depth_total Current pending queue jobs.
# TYPE queue_depth_total counter
queue_depth_total 17
~~~

Đoạn này có thể parse PASS nhưng sai **metric kind**: queue depth có thể giảm, nên thường là Gauge. Một lần scrape không chứng minh Counter monotonicity, cần so nhiều snapshots/process restarts.

Điều này quan trọng khi sự cố `up=1` nhưng `rate(queue_depth_total[5m])` bất thường: đừng sửa parser/Content-Type, hãy sửa instrumentation/metric contract.

### 6.11. Một lỗi naming có thể do scheme, không phải dữ liệu hỏng

Tên `http.server.duration` có dấu chấm không phù hợp regex legacy nhưng có thể hợp lệ trong Prometheus 3.x UTF-8 scheme nếu serialization/escaping đúng. Nếu Prometheus đang chạy `metric_name_validation_scheme: legacy`, tên đó có thể bị từ chối hoặc được yêu cầu escape.

Không “sửa” tất cả tên Unicode bằng cách thay thành underscores nếu không đánh giá nguy cơ collision `a.b` và `a_b`, tác động PromQL và recording rules.

## 7. OpenMetrics text: lỗi `# EOF`, `UNIT`, exemplars và version

### 7.1. OpenMetrics 1.0 không phải “text/plain có comment thêm”

OpenMetrics 1.0 có media type:

~~~http
Content-Type: application/openmetrics-text;version=1.0.0; charset=utf-8
~~~

Ví dụ tối giản hợp lệ về ý tưởng:

~~~text
# TYPE cache_evictions counter
# HELP cache_evictions Total cache evictions.
cache_evictions_total 7
# EOF
~~~

Cấu trúc OpenMetrics có rules về family names, suffix `_total`, `UNIT`, exemplars và marker EOF mà một parser text 0.0.4 không hoàn toàn thay thế được. Khi debug, kiểm đúng **format được công bố**, không ép về Prometheus text theo thói quen.

### 7.2. Thiếu `# EOF` là dấu hiệu mạnh

Ví dụ:

~~~text
# TYPE worker_jobs counter
# HELP worker_jobs Jobs completed.
worker_jobs_total 12
~~~

Nếu response có `Content-Type: application/openmetrics-text;version=1.0.0` nhưng thiếu `# EOF`, body chưa phải một OpenMetrics text 1.0 stream hợp lệ. Nó có thể bị cắt bởi proxy/timeout hoặc exporter không chèn marker đúng.

Không khắc phục bằng đổi `Content-Type` sang `text/plain` trừ khi serializer thực sự có nội dung **hợp Prometheus text 0.0.4** sau khi kiểm tra metadata/suffix rules.

### 7.3. `# EOF` không phải comment trang trí

`# EOF` là marker kết thúc stream theo OpenMetrics. Sau nó không nên thêm một family hoặc JSON debug text. Nếu serializer nối thêm debug metrics sau EOF, parser có thể từ chối hoặc bỏ dữ liệu theo implementation.

Tương tự nếu proxy truncate trước EOF, HTTP status đã được gửi là 200 không chứng minh body hoàn chỉnh. Thu raw body và kiểm body tail, Content-Length/chunk framing, logs.

### 7.4. `# UNIT` phải phản ánh đơn vị thực

Ví dụ:

~~~text
# TYPE worker_duration_seconds histogram
# UNIT worker_duration_seconds seconds
# HELP worker_duration_seconds Duration of completed jobs.
worker_duration_seconds_bucket{le="0.1"} 3
worker_duration_seconds_bucket{le="0.5"} 8
worker_duration_seconds_bucket{le="+Inf"} 10
worker_duration_seconds_sum 2.4
worker_duration_seconds_count 10
# EOF
~~~

Mục tiêu ví dụ: xem `# UNIT` là **metadata** và bucket bounds là seconds. Nếu app phát milliseconds nhưng `UNIT`/name suffix nói seconds, format có thể parse mà SLI sai một nghìn lần; đó là lỗi contract ngữ nghĩa.

*Lưu ý tương thích:* Các loại family/suffix/naming trong OpenMetrics có yêu cầu cụ thể theo spec. Khi viết test chính thức, dùng fixture đã được parser OpenMetrics hợp version chấp nhận; không lấy một đoạn minh họa làm bằng chứng tương thích với mọi exporter/backend.

### 7.5. Exemplar parsing khác histogram value parsing

OpenMetrics có thể gắn exemplars như trace/span IDs với counter/histogram observations. Một exporter nâng phiên bản bắt đầu phục vụ exemplars trong OpenMetrics nhưng có proxy rewrite Content-Type thành legacy text có thể gặp parse failure.

Đừng xóa exemplars chỉ để sửa lỗi header: xác định scraper/backend hỗ trợ OpenMetrics, content negotiation thực, và liệu client library đang phát đúng syntax/version.

### 7.6. Client library mismatch khi có nhiều handlers

Một ứng dụng có thể dùng client library cũ phát Prometheus 0.0.4 cho `/metrics` nhưng framework middleware dùng formatter OpenMetrics cho một số route. Khi deploy, `Accept` có thể khiến ứng dụng chọn nhánh mới chưa được test.

Kiểm cả hai nhánh bằng `Accept: text/plain;version=0.0.4` và `Accept: application/openmetrics-text;version=1.0.0`; **không** chỉ kiểm request không có Accept. Nếu một nhánh sai, hạ ưu tiên protocol trong job tạm thời có thể khôi phục scrape nhưng phải sửa exporter tại nguồn.

### 7.7. OpenMetrics 0.0.1 và 2.0 không được suy chung rules

Một target quảng cáo `version=0.0.1` là định dạng lịch sử; không kết luận nó có toàn bộ tính năng OM1 hiện tại. Ngược lại, OM2 experimental có mở rộng đáng kể cho composite measurements.

Trong runbook, ghi rõ **version trong HTTP response**, không viết chỉ “OpenMetrics”. Cùng MIME base `application/openmetrics-text` nhưng `version` khác tạo protocol contract khác.

## 8. Protobuf, native histograms, gzip: lỗi khó nhìn bằng mắt

### 8.1. Protobuf phải là delimited MetricFamily stream

Theo docs Prometheus, response:

~~~http
Content-Type: application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited
~~~

có body là **binary protobuf** theo framing length-delimited. Nếu exporter gửi JSON có media type protobuf, parser fail. Nếu exporter gửi `MetricFamily` protobuf bytes nhưng bỏ varint length prefix, payload cũng không đúng format scrape.

Không nhìn thấy text `# HELP` khi dùng curl không có nghĩa exporter hỏng; bạn có thể đang nhận **đúng binary data**.

### 8.2. Khi `scrape_native_histograms` thay đổi ưu tiên format

Prometheus configuration hiện hành nêu default `scrape_protocols` có thể **bắt đầu bằng `PrometheusProto`** khi `scrape_native_histograms: true`. Nếu exporter có một path protobuf chưa được test, bật native histogram scraping có thể vô tình chuyển request từ text sang protobuf và phát sinh lỗi mới.

Chẩn đoán cần:

1. Xem loaded `scrape_protocols` và `scrape_native_histograms`.
2. Thu `Accept` Prometheus thực gửi hoặc tái hiện tương đương.
3. Xem response Content-Type từ target dưới hai lựa chọn.
4. Kiểm binary protobuf serialization và client library version.
5. Nếu cần rollback trong lab, cố định ưu tiên text trong job phù hợp **sau đánh giá ảnh hưởng native histograms**.

Không coi protobuf format là thứ đã bị loại bỏ; Prometheus 3.x vẫn sử dụng và duy trì nó.

### 8.3. Protobuf không đồng nhất với Remote Write

`PrometheusProto` ở scrape exposition dùng `io.prometheus.client.MetricFamily`. Prometheus Remote Write protocol dùng endpoint/payload khác (snappy/protobuf theo spec remote-write). OTLP protobuf/gRPC cũng là protocol khác.

Không dùng sample Remote Write/OTLP làm body cho `GET /metrics` với Content-Type protobuf exposition. Ngay cả khi tất cả đều “protobuf”, schemas và framing/transport **không tương thích trực tiếp**.

### 8.4. Binary payload bị log thành text gây hiểu nhầm

Nếu debug console in ký tự lạ hoặc replacement symbols, đó có thể là protobuf/gzip bytes, không phải Unicode metrics names sai. Không cố `sed`/`grep` trên binary để phân tích histogram samples.

Lưu response bytes vào file **chỉ trong lab được phép** và dùng tool decode đúng schema; nếu có secrets/exemplars nhạy cảm, redact trước khi chia sẻ. Với lỗi production, thường đủ lấy Content-Type, length, checksum và một số metadata thay vì copy toàn bộ payload.

### 8.5. Gzip giải nén lỗi trước parser

Một thử nghiệm so hai request (trên lab):

~~~bash
curl --fail --silent --show-error \
  -H 'Accept-Encoding: identity' \
  -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics'
~~~

Và:

~~~bash
curl --fail --silent --show-error --compressed \
  -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics'
~~~

`--compressed` có thể yêu cầu nén và giải nén response tự động. Nếu nhánh gzip lỗi nhưng identity thành công, điều tra exporter/proxy gzip implementation hoặc data truncation, không thay `fallback_scrape_protocol`.

### 8.6. Payload lớn, timeouts và limits

Một exporter có 400.000 series có thể mất nhiều thời gian serialize/nén, vượt `scrape_timeout`, body size limit hoặc gateway timeout. Result có thể là timeout/truncated body/`unexpected EOF`. Đây là performance/cardinality issue, không nhất thiết một lỗi HELP/TYPE.

Những chiến lược đúng:

- Giảm unbounded label cardinality và đếm series per family.
- Kiểm `scrape_samples_scraped`/`scrape_duration_seconds` nếu scrape thành công.
- Phân tích body bytes, exporter CPU/RAM/GC và proxy timeout.
- Dùng `sample_limit`, `body_size_limit`, `label_limit` theo capacity policy.
- Điều chỉnh timeouts sau khi phân tích khối lượng, không che serializer bug.

### 8.7. Headers/versions là dữ liệu cần lưu trong incident

Bản ghi tối thiểu:

~~~text
Exporter/client library version:
Prometheus version/config:
Actual scrape URL:
Request Accept / Accept-Encoding:
Response HTTP status:
Response Content-Type / Content-Encoding:
Body bytes received/expected:
Protocol (text0.0.4/text1.0/OM0.0.1/OM1/proto):
Parser/decoder error:
Affected target job/instance:
Observed impact on TSDB/PromQL:
~~~

Một screenshot `curl /metrics` trong browser không chứa đủ thông tin để chẩn đoán giao thức.


## 9. Cấu hình `scrape_protocols`: ưu tiên và ràng buộc theo version

### 9.1. Danh sách protocol names phải đúng chính tả

Trong `prometheus.yml`, một job có thể khai báo:

~~~yaml
scrape_configs:
  - job_name: payment-exporter
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /metrics
    scrape_protocols:
      - OpenMetricsText1.0.0
      - OpenMetricsText0.0.1
      - PrometheusText1.0.0
      - PrometheusText0.0.4
    static_configs:
      - targets:
          - payment-exporter.internal:9102
~~~

Danh sách trên được sắp từ **ưu tiên cao đến thấp**. Nó không nói rằng exporter đã chọn OpenMetrics; phải xem `Content-Type` response. Các giá trị là tên enum dạng case-sensitive và khác `text/plain`/`application/openmetrics-text`.

Trước khi triển khai, dùng `promtool check config` và xem phiên bản Prometheus/loaded config; phiên bản cũ có thể chưa hỗ trợ `PrometheusText1.0.0` hoặc settings mới.

### 9.2. Default protocol order có thể thay đổi theo tính năng

Tài liệu cấu hình Prometheus latest mô tả:

- Nếu `scrape_native_histograms: false` và không override, default ưu tiên các **OpenMetrics text** rồi **Prometheus text** versions.
- Nếu `scrape_native_histograms: true`, default đưa **`PrometheusProto` lên đầu**, rồi đến các text formats.

Không hardcode giả định default protocol order trong một runbook áp dụng cho mọi Prometheus versions. Trong môi trường HA hay rolling upgrades, hai Prometheus replicas có version/flags khác nhau có thể gửi `Accept` khác nhau và kích hoạt những nhánh serializer khác trong cùng exporter.

### 9.3. Ví dụ cố định ưu tiên text cho một exporter legacy

~~~yaml
scrape_configs:
  - job_name: legacy-node
    scrape_protocols:
      - PrometheusText0.0.4
    static_configs:
      - targets: ["legacy-node.internal:9100"]
~~~

Điều này chỉ **đề nghị** text 0.0.4; không sửa response header/body của exporter. Nếu exporter không tuân theo `Accept` và vẫn phát protobuf, lần scrape sẽ không được “dịch tự động” thành text bởi Prometheus.

Chọn ưu tiên khác có thể làm **mất khả năng lấy native histogram** hoặc những metadata mới; cần đồng bộ SLI/query contract nếu rollback format.

### 9.4. `fallback_scrape_protocol` là một tùy chọn riêng

~~~yaml
scrape_configs:
  - job_name: legacy-without-header
    scrape_protocols:
      - PrometheusText0.0.4
    fallback_scrape_protocol: PrometheusText0.0.4
    static_configs:
      - targets: ["legacy-without-header.internal:9102"]
~~~

Nếu `Content-Type` response không hợp lệ, fallback chọn **parser text 0.0.4**. Nếu body thực lại là OpenMetrics/protobuf/HTML, fallback không bảo đảm thành công, thậm chí gây thông báo parser khó hiểu hơn.

**Không** dùng fallback để “bỏ qua content-type checking” trên mọi job và cho phép bất kỳ payload nào. Cần document lý do, đặt expiry và test trước khi chọn.

### 9.5. Global vs per-job: phạm vi ảnh hưởng

Có thể định nghĩa protocols dưới `global` hoặc trong `scrape_configs`. Cấu hình per-scrape job override các giá trị global phù hợp.

Một thay đổi `global.scrape_protocols` có thể làm **hàng nghìn targets** chọn nhánh serializer khác nhau cùng lúc. Trước khi đổi global:

1. Inventory exporter families/client library versions.
2. Test `Accept` behavior trên đại diện của mọi loại.
3. Benchmark performance/bytes và native-histogram coverage.
4. Canary một nhóm jobs.
5. Mở rộng có kế hoạch và giữ rollback.

Fallback thì nên ưu tiên **per-job** khi chỉ một exporter có header legacy không chuẩn.

### 9.6. Các biến liên quan nhưng không cùng nhiệm vụ

| Cấu hình | Điều khiển | Không xử lý |
|---|---|---|
| `scrape_protocols` | Danh sách/ưu tiên gửi trong Accept | Sửa malformed body |
| `fallback_scrape_protocol` | Parser khi Content-Type blank/invalid | Sửa HTTP 401 hoặc TLS |
| `metrics_path` | URL path gọi | Exposition grammar |
| `scheme` | http/https | Metric type/labels |
| `enable_compression` | Gửi yêu cầu nén/không nén | Parser UTF-8/HELP |
| `scrape_native_histograms` | Ưu tiên/nhận native histograms theo version | Dịch mọi format tùy ý |
| `metric_name_validation_scheme` | Quy tắc tên UTF-8/legacy | Sửa HEADER sai |
| `metric_name_escaping_scheme` | Yêu cầu escaping khi scrape | Lỗi auth/no target |
| `sample_limit` | Số samples tối đa | Sai Content-Type |
| `body_size_limit` | Kích thước body tối đa | Sai TYPE/HELP |
| `honor_labels` | Cách xử lý target/exported label conflicts | HTTP negotiation |

### 9.7. Cấu hình hợp lệ chưa đủ chứng minh runtime đúng

`promtool check config prometheus.yml` chỉ xác nhận cấu hình parse/semantic theo validation hiện có. Nó không thực hiện HTTP GET tới tất cả targets, không kiểm tra phản hồi `Content-Type` của exporter và không phát hiện server A/B dùng hai libraries phát formats khác nhau.

Sau reload/rollout, đọc `/api/v1/status/config` của Prometheus đã nạp và kiểm Targets/`up`, không tự suy runtime đang dùng local YAML bạn vừa sửa.

## 10. Prometheus Operator và Kubernetes: đường điều khiển protocol

### 10.1. ServiceMonitor/PodMonitor có thể đặt scrape protocols

Theo Prometheus Operator API reference hiện hành, `ServiceMonitorSpec`/`PodMonitorSpec` có các fields như `scrapeProtocols`, `fallbackScrapeProtocol` (tùy CRD và Prometheus versions).

Một đoạn ServiceMonitor minh họa:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: legacy-exporter
  namespace: monitoring
spec:
  selector:
    matchLabels:
      app: legacy-exporter
  namespaceSelector:
    matchNames:
      - workloads
  scrapeProtocols:
    - PrometheusText0.0.4
  fallbackScrapeProtocol: PrometheusText0.0.4
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
~~~

Đây là **ví dụ có chủ đích** cho một exporter legacy đã biết body đúng 0.0.4 nhưng thiếu Content-Type; không áp dụng mặc định cho mọi ServiceMonitor. Các label/namespace/service port phải tồn tại và Prometheus CR phải chọn được Monitor thì mới sinh target.

**Version check:** Operator API nêu `scrapeProtocols` cần Prometheus ≥2.49, `PrometheusText1.0.0` cần ≥3.0, `fallbackScrapeProtocol` cần ≥3.0. Kiểm tra phiên bản Operator/CRD actual, không chỉ tài liệu latest.

### 10.2. Trường `fallbackScrapeProtocol` không nằm trong endpoint item ở mọi CR

Trong API reference, `scrapeProtocols`/`fallbackScrapeProtocol` của ServiceMonitor thường nằm dưới **`spec`** của Monitor, không phải bạn tự thêm vào `spec.endpoints[0]` nếu CRD không khai báo. PodMonitor có `spec.podMetricsEndpoints` để chọn path/port.

Không dựa vào YAML nhìn “hợp lý”: cần xem CRD OpenAPI schema, đối chiếu rendered configs/Operator reconcile logs trước khi xác nhận change hiệu lực.

### 10.3. Từ ServiceMonitor đến actual scrape config

~~~mermaid
flowchart LR
  SM["ServiceMonitor/PodMonitor<br/>spec.scrapeProtocols"] --> O["Prometheus Operator"]
  O --> C["Generated Prometheus scrape_config"]
  C --> P["Prometheus runtime + reloader"]
  P --> E["Exporter HTTP GET<br/>Accept/Content-Type"]
  E --> T["Targets health/lastError"]
~~~

Một CR được Kubernetes API chấp nhận **không tự chứng minh** Operator đang chọn nó, render đúng protocol, Prometheus đã reload, hoặc target trả content-type hợp lệ.

Cần kiểm đủ: Monitor selected → generated config → loaded runtime config → target HTTP response.

### 10.4. Port name và path là lỗi phổ biến trước negotiation

ServiceMonitor `endpoints.port` thường tham chiếu **Service port name** (ví dụ `metrics`), trong khi PodMonitor `podMetricsEndpoints.port` tham chiếu **Pod container port name**. Chọn sai port có thể làm target không xuất hiện, hoặc scrape nhầm application HTTP port và nhận HTML.

Khi `Content-Type: text/html`, hãy đối chiếu `scrapeUrl` với Service/Pod/ServiceMonitor paths/ports và reverse proxy routes. Không mặc định lỗi do exporter không hỗ trợ OpenMetrics.

### 10.5. Helm chart values có thể không ánh xạ 1:1

Chart kube-prometheus-stack và Operator CRD có versions riêng; key trong `values.yaml` có thể được rename, chart templates có thể không truyền field qua, hoặc upgrade CRDs chưa diễn ra.

Đừng sửa một key tự đoán rồi cho rằng Prometheus đã đổi Accept. Cần kiểm **rendered Prometheus CR/ServiceMonitor và loaded scrape config**, và ghi commit/chart version.

### 10.6. Nếu Monitor bị nhiều Prometheus instances chọn

Một Monitor có thể được chọn bởi hai Prometheus CR với config/versions khác nhau. Một target trả OpenMetrics trên Prometheus A nhưng legacy text trên Prometheus B do `Accept` khác nhau; nếu một nhánh serializer lỗi, chỉ một instance có `up=0`.

Đừng cố gắng sửa exporter theo một query endpoint duy nhất. Kiểm cả replicas/Prometheus instances, SLO impact, và đồng bộ version/feature rollout có chủ đích.

### 10.7. Canary thay vì đổi toàn bộ ServiceMonitors

Khi cần fallback protocol cho một nhóm exporter legacy:

1. Tạo PR thay đúng Monitor/jobs (không tự sửa mọi CR).
2. Verify CRD field/Prometheus version.
3. Validate rendered config và rollback path.
4. Apply canary theo policy quản lý cluster.
5. Check `scrapeUrl`/`lastError`/`up` và raw metrics presence.
6. Giữ issue để sửa exporter Content-Type tại nguồn.
7. Xóa fallback khi exporter đã chuẩn và test anti-regression.

Nếu fallback giúp `up=1` nhưng business metrics bị drop hay unit drift, không đóng incident.

## 11. Targets API và self-metrics: quan sát dấu vết từ Prometheus

### 11.1. Đọc trạng thái target qua HTTP API

Trên môi trường có quyền read-only:

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

Những fields quan trọng:

| Field | Ý nghĩa | Khi troubleshooting |
|---|---|---|
| `activeTargets` | Targets hiện được scrape | Có target thực không? |
| `droppedTargets` | Targets bị drop nếu được giữ theo config | Discovery/relabel |
| `discoveredLabels` | Metadata labels từ service discovery | Xem `__address__`, `__metrics_path__` |
| `labels` | Nhãn target sau target relabel | So job/instance/namespace |
| `scrapeUrl` | URL Prometheus sẽ gọi | Path/port/scheme thực |
| `lastError` | Lỗi lần scrape gần nhất nếu có | Header/parser/network/limit |
| `lastScrape` | Thời điểm scrape gần nhất | Freshness |
| `lastScrapeDuration` | Thời gian scrape | Timeouts/proxy bottleneck |
| `health` | UP/DOWN/unknown | Mức lỗi hiện tại |

Không tự hardcode wording của `lastError`: messages có thể thay đổi theo parser/version. Lưu **nguyên văn phần có liên quan** nhưng redact sensitive paths/URLs.

### 11.2. Một mẫu `lastError` chỉ là ví dụ diễn giải

~~~text
lastError: server returned HTTP status 401 Unauthorized
~~~

→ Kiểm client auth/authorization.

~~~text
lastError: unsupported Content-Type: application/json
~~~

→ Kiểm response protocol, exporter/proxy handler.

~~~text
lastError: decoding of text format failed ...
~~~

→ Kiểm body bytes, HELP/TYPE/labels/newline/schema.

~~~text
lastError: sample limit exceeded ...
~~~

→ Kiểm cardinality/scrape config, không sửa Content-Type.

Các chuỗi là **minh họa nhóm lỗi**, không cam kết chính xác log text ở mọi Prometheus builds.

### 11.3. `up` và những series tự sinh

Prometheus lưu các self-metrics per scrape như:

~~~promql
up{job="legacy-exporter"}
~~~

~~~promql
scrape_samples_scraped{job="legacy-exporter"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="legacy-exporter"}
~~~

~~~promql
scrape_duration_seconds{job="legacy-exporter"}
~~~

~~~promql
scrape_series_added{job="legacy-exporter"}
~~~

Ý nghĩa:

- `up=1`: scrape được xem thành công.
- `up=0`: scrape thất bại, bất kể lỗi do HTTP, parser hay một giới hạn nào khác.
- Sample count trước/sau metric relabeling giúp phân biệt exporter phát dữ liệu và TSDB giữ lại những samples nào.
- `scrape_duration_seconds` giúp xem gần timeout và performance.
- `scrape_series_added` cho ước lượng series mới do scrape.

Nếu target đã bị **drop trước scrape**, không chắc có `up` series cho target đó; phải xem discovery.

### 11.4. Các metric scrape bổ sung tùy phiên bản

Tài liệu hiện hành có những metrics như `scrape_timeout_seconds`, `scrape_sample_limit` và `scrape_body_size_bytes` khi cấu hình hỗ trợ `extra_scrape_metrics`/feature tương ứng (Operator API nêu yêu cầu Prometheus ≥3.10 cho field `extraScrapeMetrics`). Không mặc định chúng luôn tồn tại.

Khi troubleshooting, đọc `/metrics`/loaded config của server để xác minh tên và việc enable, tránh viết alert dựa trên series vắng do version. Với `scrape_body_size_bytes`, một response vượt `body_size_limit` có thể dùng sentinel value khác response thất bại loại khác theo docs.

### 11.5. Nếu target DOWN thì query có thể không có sample mới

Khi scrape fail, application metrics trong TSDB giữ lịch sử nhưng có thể trở nên stale/no-data sau lookback hoặc staleness handling. Dashboard vẫn hiển thị historical samples một lúc không có nghĩa lỗi Content-Type đã được sửa.

Đặt alert dựa trên `up` hoặc missing-target inventory, và theo dõi **business metric freshness**; không cho phép một rule `or vector(0)` che toàn bộ missing metrics.

### 11.6. Nếu target UP nhưng business metric mất

Có thể:

- Exporter chuyển format thành công nhưng đổi **metric name** do UTF-8 escaping.
- `metric_relabel_configs` drop names/labels.
- ServiceMonitor/PodMonitor target labels/`honor_labels` thay đổi.
- App không tạo metric vì lazy initialization.
- Grafana đang query sai Prometheus datasource/tenant.
- Recording rule dùng old labels/names.
- Remote write pipeline khác local TSDB.

Lúc này sửa Content-Type hoặc ép fallback không đúng tầng. So raw exporter sample names với series đã ingest, loaded relabel config và PromQL.

### 11.7. Chuỗi evidence minimal

~~~text
Prometheus build/version:
Affected scrape pool/job:
Target scrapeUrl:
Targets health,lastScrape,lastError:
Actual Accept:
HTTP response status/Content-Type/Content-Encoding:
Raw body sample, length, EOF/framing:
Parsed samples/body limits:
PromQL up, scrape_samples_scraped, post_metric_relabeling:
Metric name/labels observed in TSDB:
Query/rule/dashboard impact:
~~~

Lưu UTC timestamps để so với exporter rollout/Prometheus upgrade/Ingress changes.

## 12. Tái hiện request bằng `curl` mà không làm sai điều kiện

### 12.1. Vì sao `curl /metrics` có thể cho kết quả khác Prometheus?

Một request curl mặc định:

~~~bash
curl 'http://127.0.0.1:9102/metrics'
~~~

có thể không gửi `Accept` và `Accept-Encoding` giống Prometheus. Client library có thể chọn legacy text khi `Accept` trống, nhưng chọn OpenMetrics/protobuf khi scraper ưu tiên. Do đó “curl nhìn đẹp” chỉ chứng minh **một nhánh negotiation** đúng.

Mục tiêu là tái hiện **đúng URL và request headers** trong một môi trường có quyền, càng sát scrape thực tế càng tốt.

### 12.2. Thu headers và body **bằng GET**, không chỉ HEAD

~~~bash
curl --fail --silent --show-error \
  --dump-header /tmp/metrics.headers \
  --output /tmp/metrics.body \
  'http://127.0.0.1:9102/metrics'
~~~

HTTP HEAD đôi khi bị exporter từ chối hoặc middleware trả header khác GET. Vì Prometheus scrape bằng **GET**, hãy thu GET response.

Trên máy lab, `/tmp/metrics.headers` và `.body` là artifact tạm. Đảm bảo đường dẫn thuộc nơi được phép, quyền file phù hợp và dọn sau khi dùng. Không chuyển nguyên artifacts sang ticket public khi chứa labels/metadata nhạy cảm.

### 12.3. Thử Prometheus text 0.0.4 rõ ràng

~~~bash
curl --fail --silent --show-error \
  -H 'Accept: text/plain;version=0.0.4' \
  --dump-header /tmp/metrics-text.headers \
  --output /tmp/metrics-text.body \
  'http://127.0.0.1:9102/metrics'
~~~

Kỳ vọng ở lab: response `Content-Type` là text 0.0.4 hoặc một định dạng khác vẫn hợp lệ theo policy. Nếu exporter trả body OM1/protobuf trong khi tự gắn `text/plain;version=0.0.4` thì cần sửa exporter.

**Không xem lệnh này mô phỏng chính xác** list q-values mà Prometheus gửi ở production; nó cô lập một nhánh response.

### 12.4. Thử OpenMetrics 1.0

~~~bash
curl --fail --silent --show-error \
  -H 'Accept: application/openmetrics-text;version=1.0.0;escaping=allow-utf-8' \
  --dump-header /tmp/metrics-om.headers \
  --output /tmp/metrics-om.body \
  'http://127.0.0.1:9102/metrics'
~~~

Nếu nhận `Content-Type: application/openmetrics-text;version=1.0.0`, kiểm cuối body có `# EOF` đúng format, HELP/TYPE/UNIT naming phù hợp.

Nếu exporter không hỗ trợ OM1, việc chọn text 0.0.4 vẫn có thể đúng; đừng coi không đáp lại OM1 là lỗi nếu text 0.0.4 được chấp nhận và Prometheus job có lựa chọn ấy.

### 12.5. Thử gzip và không gzip

~~~bash
curl --fail --silent --show-error \
  --compressed \
  -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics'
~~~

~~~bash
curl --fail --silent --show-error \
  -H 'Accept-Encoding: identity' \
  -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics'
~~~

Nếu chỉ một nhánh thất bại, kiểm `Content-Encoding`/proxy compression. Không sửa parser format để chữa gzip bytes không hợp lệ.

### 12.6. Thử protobuf đúng cách

Để kích hoạt nhánh protobuf trên lab:

~~~bash
curl --fail --silent --show-error \
  -H 'Accept: application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited' \
  --dump-header /tmp/metrics-proto.headers \
  --output /tmp/metrics-proto.body \
  'http://127.0.0.1:9102/metrics'
~~~

Sau đó xem header thực. Nếu response là protobuf, **không in bytes trực tiếp ra terminal** và không pipe vào text `promtool check metrics`. Dùng decoder dành cho delimited `MetricFamily` hoặc Prometheus lab scrape để kiểm round-trip.

### 12.7. Có authentication thì không log credentials

Với endpoint HTTPS Basic Auth được phép, dùng prompt tương tác (không hardcode password trong script):

~~~bash
curl --fail --silent --show-error \
  --user metrics-reader \
  'https://exporter.example.invalid/metrics'
~~~

`exporter.example.invalid` là placeholder. Thực tế phải có CA/certificate/SAN hợp lệ và quyền đọc metrics. Với bearer token, dùng secret injection qua hệ thống được phép, không đưa token vào history/logs hoặc copy thẳng vào câu trả lời.

### 12.8. So đúng vantage point

Một curl từ laptop:

- Có DNS/Service mesh route khác với Prometheus Pod.
- Có hoặc không có auth/mTLS identity.
- Có thể đi qua proxy corporate, trong khi Prometheus Pod đi trực tiếp.
- Có `Accept` khác.
- Có network policy/timeout khác.

Nếu curl laptop thành công nhưng Prometheus DOWN, thử từ một **diagnostic context đã được phê duyệt cùng network path** (hoặc xem proxy logs), không tự tạo privileged debug Pod/port-forward production ngoài policy.

### 12.9. Dùng raw evidence, không chỉ text screenshots

Bộ so sánh tối thiểu:

~~~text
Run A: Accept text/plain;version=0.0.4
  HTTP status:
  Content-Type:
  Content-Encoding:
  Size:
  Body valid?:
Run B: Accept application/openmetrics-text;version=1.0.0
  HTTP status:
  Content-Type:
  EOF:
  Body valid?:
Run C: Accept protobuf delimited
  HTTP status:
  Content-Type:
  Binary framing valid?:
Prometheus actual target:
  Accept/config:
  LastError:
  LastScrape:
~~~

Nếu A PASS/B FAIL và Prometheus ưu tiên B, có thể đã tìm được nguyên nhân khác biệt, nhưng cần xác minh bằng target/proxy logs và canary trước khi đổi config.


## 13. `promtool`, kiểm thử HTTP contract và giới hạn của linter

### 13.1. `promtool check metrics` đọc body qua stdin

Một ví dụ trên máy lab:

~~~bash
curl --fail --silent --show-error \
  -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics' \
  | promtool check metrics
~~~

Theo tài liệu, lệnh kiểm/lint Prometheus metrics qua **standard input**. Dùng phiên bản `promtool` tương thích với Prometheus và exposition scheme của exporter. Nếu response là protobuf binary hoặc OpenMetrics với những constructs validator chưa hỗ trợ, không kết luận endpoint sai chỉ vì **text-oriented linter** không phân tích được đúng format.

Đặc biệt, `promtool` **không nhìn HTTP response headers** trong pipeline này; nó không xác nhận Content-Type, redirect chain hoặc Content-Encoding. Vì vậy body parse PASS không chứng minh scrape Prometheus 3.x sẽ PASS.

### 13.2. Lint và parse là hai việc khác nhau

~~~bash
cat metrics.prom | promtool check metrics --lint=all
~~~

~~~bash
cat metrics.prom | promtool check metrics --lint=none
~~~

- `--lint=all` bật kiểm tra naming/consistency mà tool cung cấp.
- `--lint=none` tắt **lint quy ước**, không hứa bỏ toàn bộ yêu cầu parser/format.
- `--extended` cung cấp thêm thống kê cardinality liên quan payload.

Đừng dùng `--lint=none` trong CI chỉ vì một metric tên không chuẩn mà không làm rõ owner/migration; ngược lại, không nhầm warnings về convention với **parser error làm target DOWN**.

### 13.3. `promtool check metrics --extended` tìm exporter gây bùng series

~~~bash
cat metrics.prom | promtool check metrics --extended
~~~

Lệnh này giúp phát hiện số series trong một snapshot tăng bất thường. Nhưng nó không biết:

- Toàn bộ 200 replicas của deployment.
- Series đã churn trong nhiều ngày.
- Các nhãn bị metric relabeling xóa sau scrape.
- Số labels/samples bị `sample_limit` từ chối trên Prometheus.
- Prometheus đã dùng body format khác do negotiation.

Vì vậy `--extended` bổ sung bằng chứng, không thay TSDB cardinality/limits monitoring.

### 13.4. `promtool check config` là công cụ khác

~~~bash
promtool check config prometheus.yml
~~~

Công cụ kiểm cú pháp/schema/config references, không thực hiện HTTP GET tới exporter. Một config có:

~~~yaml
scrape_protocols:
  - OpenMetricsText1.0.0
  - PrometheusText0.0.4
~~~

có thể pass config validation ngay cả khi exporter thật luôn trả `Content-Type: application/json` hoặc OpenMetrics thiếu `# EOF`. Cần **staging scrape test** riêng.

### 13.5. Test headers bằng request thật, body bằng parser phù hợp

Một CI lab có thể làm:

~~~bash
set -euo pipefail

curl --fail --silent --show-error \
  -H 'Accept: text/plain;version=0.0.4' \
  --dump-header /tmp/metrics.headers \
  --output /tmp/metrics.prom \
  'http://127.0.0.1:9102/metrics'

promtool check metrics < /tmp/metrics.prom
~~~

Sau đó code/test chuyên biệt kiểm:

- Header `Content-Type` xác định và phù hợp `text/plain;version=0.0.4`.
- Body không phải HTML/JSON error.
- LF cuối body.
- Metrics family quan trọng tồn tại.
- Không có duplicate identity/labels.
- No PII/cardinality explosion.

Các file dưới `/tmp` ở đây chỉ là ví dụ CI/lab. Nếu có dữ liệu nội bộ, đặt permissions và xóa artifacts theo policy; không xuất raw metrics ra CI công khai.

### 13.6. Bộ fixtures kiểm tra đúng tầng

| Fixture | Linter text body | HTTP/staging contract |
|---|---|---|
| Text 0.0.4 đúng, header đúng | PASS | PASS |
| Text đúng, thiếu Content-Type | Có thể PASS | FAIL nếu Prometheus 3.x không fallback |
| Text đúng, header `text/html` | Có thể PASS | FAIL |
| OpenMetrics1 thiếu EOF | Không thể suy từ text linter chung | FAIL OM1 |
| Binary protobuf đúng | Không dùng text linter | PASS nếu decoder/protocol đúng |
| Protobuf thiếu delimited framing | Không dùng text linter | FAIL protobuf |
| Gzip bị khai báo sai | Nếu đã decompress ngoài có thể PASS | FAIL HTTP decoding |
| Text có TYPE trùng | FAIL/diagnostic tùy parser | FAIL |
| Counter phát delta thay cumulative | Từng snapshot có thể PASS | FAIL semantic SLI |
| Nhãn `request_id` mỗi request | Có thể PASS | FAIL cardinality policy |
| Response vượt body_size_limit | Parser body riêng có thể PASS | FAIL Prometheus scrape |
| Metric bị relabel drop | Raw body PASS | Business metric no-data |
| Login HTML HTTP 200 | FAIL body | FAIL protocol/auth |

### 13.7. Chú ý return codes và pipefail

Một pipeline:

~~~bash
curl -s 'http://127.0.0.1:9102/metrics' | promtool check metrics
~~~

có thể có kết quả gây nhầm khi curl fail và command sau vẫn nhận stdin rỗng. Dùng `--fail --show-error` và `set -o pipefail` ở shell có hỗ trợ để không che lỗi upstream.

Không mặc định mọi promtool warning có cùng exit code qua các versions; quy định CI gate theo `promtool --help`/actual implementation và một vài fixtures fail có chủ đích.

### 13.8. Kiểm thử HTTP request đôi khi đòi fake server

Một hệ thống kiểm thử chuyên biệt có thể khởi tạo mock HTTP server trong **test environment** để trả:

- Status 200 + thiếu header.
- Status 200 + JSON Content-Type.
- Header OM1 + thiếu EOF.
- Gzip header không đúng bytes.
- Protobuf Content-Type + invalid framing.
- Body cắt giữa chừng.
- Header/format thay đổi theo `Accept`.
- Two different backend replicas.

Khi upgrade Prometheus, chạy staging scrape vào các fixtures và ghi expected `up`/`lastError`. Đừng chạy mock handler hoặc thay /metrics response của production để test negative cases.

## 14. Phân biệt lỗi format với limits, relabeling và ingestion

### 14.1. `sample_limit`/`body_size_limit` khiến scrape fail dù body hợp lệ

Một cấu hình có giới hạn:

~~~yaml
scrape_configs:
  - job_name: checkout-exporter
    scrape_interval: 30s
    scrape_timeout: 10s
    sample_limit: 20000
    label_limit: 30
    label_name_length_limit: 128
    label_value_length_limit: 512
    body_size_limit: 8MB
    static_configs:
      - targets: ["checkout-exporter.internal:9102"]
~~~

Đây là **giá trị minh họa**, không phải baseline khuyên dùng. Theo docs, vượt một số scrape limits có thể làm **toàn bộ scrape fail**. Một exporter phát 80.000 valid samples vượt `sample_limit: 20000` thì Content-Type/text parser có thể đúng, nhưng target vẫn DOWN.

`body_size_limit` được tính trên kích thước body đã giải nén theo docs; một response compressed nhỏ trên wire vẫn có thể vượt giới hạn sau decompress.

### 14.2. Label limits tính bytes, không chỉ ký tự

`label_name_length_limit` và `label_value_length_limit` áp theo bytes của UTF-8. Một label chứa tiếng Việt/emoji có thể nhiều bytes cho một ký tự hiển thị. Không dùng length của UTF-16 string/Unicode code points làm so sánh trực tiếp với bytes.

Nhưng label length limit và UTF-8 name validation là **hai cơ chế khác nhau**: một tên hợp lệ theo UTF-8 scheme vẫn có thể dài quá giới hạn.

### 14.3. Target limit có thể fail trước HTTP scrape

`target_limit` áp trên số targets sau target relabeling của một scrape config; vượt limit có thể khiến targets bị đánh dấu lỗi mà không cần exporter gửi một HTTP response. Nếu Targets có hàng chục nghìn endpoints sau thay đổi ServiceMonitor selector, lỗi không phải Content-Type.

Xem `active/dropped targets` và generated config thay vì gọi curl mọi targets rồi đoán.

### 14.4. Metric relabeling có thể che business metrics

Ví dụ:

~~~yaml
scrape_configs:
  - job_name: checkout-exporter
    static_configs:
      - targets: ["checkout-exporter.internal:9102"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop
~~~

`/metrics` chứa `debug_queue_depth`, parser PASS, `up=1`, nhưng TSDB không lưu metric ấy. Đây là behavior của **metric relabeling** nếu đúng policy, không phải scrape protocol failure.

Nếu một rule drop nhầm tất cả application metrics nhưng vẫn `up=1`, cần so `scrape_samples_scraped` với `scrape_samples_post_metric_relabeling` và query family cụ thể.

### 14.5. Staleness/lookback làm no-data sau scrape failure

Một scrape fail có thể khiến ứng dụng series biến mất khỏi instant-vector query sau staleness handling, trong khi historical range query vẫn hiển thị quá khứ. Không đổ lỗi Grafana timezone ngay khi thấy một panel trống; kiểm thời điểm `up` xuống 0, last successful scrape và exporter rollout.

Ngược lại, nếu query không ra `up` của target, có thể target đã bị drop từ discovery, nên phải xem active/dropped targets.

### 14.6. Duplicate series/label collision là lỗi ingest khác format

Hai exporters gửi cùng metric name/labels có thể hợp lệ **trên hai targets riêng** với `instance` khác nhau. Nhưng nếu relabel drop nhãn phân biệt source hoặc scrape qua load balancer trộn replicas, Prometheus có thể thấy duplicate/out-of-order samples và Counter resets giả.

Chỉnh `fallback_scrape_protocol` không chữa **series identity**. Giữ label `instance`/`pod` rõ ràng và aggregate rates ở PromQL/recording rules.

### 14.7. Native histogram migration đổi dữ liệu downstream

Một thay đổi `scrape_native_histograms` có thể làm exporter trả protobuf và Prometheus lưu native histogram samples thay vì/bên cạnh classic histogram `_bucket`. Target `up=1` nhưng query:

~~~promql
rate(http_request_duration_seconds_bucket[5m])
~~~

có thể mất series nếu classic buckets không còn được scrape. Cần inspect sample representation và dùng query đúng:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Query sau chỉ đúng nếu metrics là **native histogram cumulative** với label `service` tương ứng; không tự áp cho Gauge, Summary hay raw OTLP delta.

### 14.8. Các số liệu hiệu năng liên quan

| Signal | Câu hỏi | Nguy cơ hiểu sai |
|---|---|---|
| `up` | Scrape thành công không? | Không cho biết business metric đúng |
| `scrape_duration_seconds` | Scrape mất bao lâu? | Duration tăng không chứng minh parsing issue |
| `scrape_samples_scraped` | Scraper nhận bao nhiêu samples? | Không bằng số series TSDB lâu dài |
| `scrape_samples_post_metric_relabeling` | Còn bao nhiêu sau filter? | Không bao gồm mọi reason series absent |
| `scrape_series_added` | Series mới xấp xỉ bao nhiêu? | Không đo full cardinality/churn lịch sử |
| `prometheus_tsdb_head_series` | Số head series? | Không riêng một exporter |
| `scrape_body_size_bytes` | Kích thước response theo support | Có thể vắng tùy version/extra metrics |

Khi lỗi xảy ra mỗi vài phút sau rolling deployment, hãy ghép time series với Pod restarts, memory/GC, Ingress error rates và config changes.

## 15. UTF-8, escaping và chuyện tên metric “bị đổi” sau negotiation

### 15.1. Prometheus v3 chấp nhận UTF-8 names theo scheme

Tài liệu UTF-8 của Prometheus nói v3 có thể chấp nhận tên metric/label chứa những ký tự ngoài regex legacy, khi producer/consumer thương lượng escaping phù hợp.

Ví dụ tên:

~~~text
http.server.request.duration
~~~

không nên bị coi là **luôn sai** chỉ vì có dấu chấm. Nhưng nếu một target/consumer vẫn dùng legacy validation, tên đó cần escaping/translation, và không phải exporter nào cũng biết phục vụ cả hai nhánh.

### 15.2. `escaping` trong Accept

Ví dụ:

~~~http
Accept: application/openmetrics-text;version=1.0.0;escaping=allow-utf-8
~~~

Các schemes được docs nhắc đến:

| Scheme | Ý tưởng | Rủi ro |
|---|---|---|
| `allow-utf-8` | Giữ UTF-8 names khi cả hai bên hỗ trợ | Tooling/older backend không tương thích |
| `underscores` | Thay ký tự legacy-invalid bằng underscore | Collision `a.b` vs `a_b` |
| `dots` | Mã hóa dot/underscore đặc biệt | Query names thay, cần decode/contract |
| `values` | Mã hóa invalid chars thành Unicode values | Tên dài, dashboards phải migration |

Một exporter cần tôn trọng escaping strategy client yêu cầu nếu công bố hỗ trợ. Nếu response Content-Type/escaping không khớp với chuỗi tên thực, Prometheus có thể từ chối hoặc lưu tên không như mong đợi.

### 15.3. Hai tên khác nhau bị gộp sau escaping

Ví dụ nguồn phát:

~~~text
http.server.duration
http_server_duration
~~~

Nếu cả hai bị đưa qua scheme underscores, kết quả có thể cùng tên `http_server_duration`. Đây là **name collision**, khác với Content-Type missing. Một số parser/registry có thể báo duplicate; hệ thống khác giữ một phần và làm SLI sai.

Trước khi bật `metric_name_escaping_scheme: underscores`, kiểm tồn tại của names sau escaping, không chỉ đo HTTP status.

### 15.4. Quoted metric names và PromQL

Trong PromQL, một tên không tuân legacy syntax có thể được query qua dạng:

~~~promql
{"http.server.duration"}
~~~

và label names không legacy cũng cần quoted syntax phù hợp. Nếu exporter đã bị đổi sang `http_server_duration` sau escaping, query trên raw UTF-8 name sẽ không match. Khi Grafana no-data nhưng target `up=1`, kiểm **actual metric names trong TSDB**, không chỉ raw /metrics.

### 15.5. `metric_name_validation_scheme` khác `metric_name_escaping_scheme`

- **Validation scheme** quyết định tên sau nhận/parse có được chấp nhận không (ví dụ `utf8` hoặc `legacy`).
- **Escaping scheme** quyết định cách đề nghị exporter chuyển tên không phù hợp legacy qua negotiation.

Hai settings tương tác và per-scrape overrides có thể khác global. Đổi một setting có thể làm labels/names hoặc PromQL queries thay đổi dù exporter body không có parse error.

### 15.6. Unit/type metadata cũng có thể thay khi format đổi

Một exporter có thể phục vụ OpenMetrics với `UNIT`/exemplars nhưng text0.0.4 không có cùng metadata; đổi ưu tiên format có thể làm metadata hiển thị khác ở backend, không nhất thiết đổi numerical samples.

Nếu tên chuyển từ `http_server_duration_seconds` sang `http.server.duration`, rules cũ vẫn query old name và no-data. Cần **contract/migration plan**, đừng ép fallback cho rằng “format nào cũng như nhau”.

### 15.7. Cẩn trọng trong môi trường OTel Collector

OTel Collector `prometheus` exporter/receiver có version riêng và mapping OTel → Prometheus (names, labels, temporality, histogram representation). Khi có lỗi Content-Type sau nâng Collector, phải xem:

- Version receiver/exporter/client library.
- Nó trả text/OM/proto khi nhận `Accept`.
- Có normalize UTF-8/units/type suffix không.
- Có chuyển delta to cumulative đúng không.
- Prometheus đang query name nào sau translation.

Một series có value hợp lệ nhưng sai temporality (delta raw được gắn Counter cumulative) **không bị sửa** bằng `Content-Type` chuẩn. Đó là metric data semantics.

## 16. Runbook xử lý sự cố từ DOWN đến khôi phục

### 16.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
  A["Dashboard no-data hoặc up=0"] --> B{"Target có trong<br/>activeTargets?"}
  B -- "Không" --> D["Discovery/Monitor selection/target relabel"]
  B -- "Có" --> C{"health=up?"}
  C -- "Có" --> H["Metric relabel/names/labels/PromQL"]
  C -- "Không" --> E{"lastError nhóm nào?"}
  E -- "HTTP/TLS" --> F["URL/port/path/proxy/auth/network"]
  E -- "Content-Type" --> G["Accept/Response MIME/fallback policy"]
  E -- "Parser/EOF/proto" --> P["Body/format/framing/encoding"]
  E -- "Limits/TSDB" --> L["Sample/body/label limits/identity"]
  F --> V["Canary, verify up + business metrics"]
  G --> V
  P --> V
  L --> V
~~~

Không chuyển thẳng từ `up=0` sang “Prometheus hỏng” hoặc “tăng timeout”. Điều tra theo mũi tên và xác nhận lại sau từng thay đổi.

### 16.2. Bước 1 — Xác định incident window và phạm vi

Ghi:

~~~text
Incident UTC start / last known good:
Prometheus Server version, instance, namespace:
Exporter application/client library versions:
Affected jobs/targets, cardinality/criticality:
Prometheus/Operator/Ingress changes trong window:
SLO/alerting impact:
Owner/incident channel:
~~~

Nếu chỉ một exporter fail, không đổi global `scrape_protocols`. Nếu toàn bộ targets fail ngay sau upgrade, xem common config/proxy/Prometheus protocol change trước khi sửa riêng từng exporter.

### 16.3. Bước 2 — Kiểm Targets và lastError trước mọi thay đổi

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

Đọc `scrapeUrl`, `health`, `lastError`, `lastScrape` và `labels`. Nếu target không có, kiểm discovery. Nếu error 401/timeout, không cần bắt đầu bằng parser. Nếu error Content-Type, ghi nguyên header actual trước khi thử fallback.

### 16.4. Bước 3 — Ghi runtime protocol config

Xác minh `scrape_protocols`, `fallback_scrape_protocol`, `scrape_native_histograms`, `metric_name_escaping_scheme`, `metric_name_validation_scheme` và `enable_compression` từ **loaded config** hoặc rendered Operator config.

Cũng ghi `metrics_path`, `scheme`, `params` và TLS/auth settings liên quan. Không cho rằng file YAML local của developer giống config mà Prometheus đang dùng.

### 16.5. Bước 4 — Reproduce request qua đúng network path

Dùng GET với `Accept`/`Accept-Encoding` gần request Prometheus, thu response status/headers/body. Nếu chỉ có quyền từ ngoài cluster, ghi limitation và nhờ owner có đường diagnostic đã duyệt; không tạo privileged Pod để vượt policy.

Chỉ cần một body sample nhỏ/metadata khi có labels nhạy cảm. Đừng paste bearer token, HTTP cookies hoặc đầy đủ internal topology vào public issue.

### 16.6. Bước 5 — Phân loại nguyên nhân trước khi sửa

| Kết luận sau kiểm tra | Cách sửa lâu dài |
|---|---|
| Missing/invalid Content-Type, body đúng text | Sửa exporter/proxy header |
| Header nói OM1, body thiếu `# EOF` | Sửa exporter serializer hoặc truncation |
| Header nói protobuf, bytes không delimited | Sửa binary framing/client library |
| Gzip header/body mismatch | Sửa reverse proxy/compression middleware |
| URL trả HTML/login | Sửa metrics_path/Ingress/auth route |
| Protocol variant lỗi khi Accept thay đổi | Fix code path/negotiation hoặc preference canary |
| UTF-8 name escaping collision | Chọn scheme/naming contract phù hợp |
| Parser error HELP/TYPE/label | Sửa instrumentation/serialization |
| Parser PASS, vượt sample/label/body limits | Giảm cardinality/response size hoặc capacity-plan |
| Target UP, business metric biến mất | Kiểm metric relabel/labels/query/format migration |

### 16.7. Bước 6 — Chọn mitigation ít ảnh hưởng nhất

Ưu tiên:

1. Sửa exporter/Ingress trả đúng `Content-Type` và bytes.
2. Nếu chưa thể sửa và **biết chắc** body legacy text 0.0.4, cân nhắc `fallback_scrape_protocol` trong job đó theo change approval.
3. Nếu một nhánh OM1/protobuf có bug, tạm ưu tiên text ở đúng job sau khi đánh giá native histogram/exemplars impact.
4. Dùng canary Prometheus/ServiceMonitor, không thay global settings đột ngột.
5. Nếu lỗi do release mới, rollback exporter/client library đã được xác minh.
6. Khi đã sửa, xóa cấu hình workaround theo owner/expiry và bổ sung regression test.

**Không** dùng `insecure_skip_verify: true`, tắt toàn bộ auth, hoặc mở metrics endpoint public để chữa lỗi status 401/403.

### 16.8. Bước 7 — Validate trước và sau rollout

Trước change:
- `promtool check config`/rendered CRD.
- HTTP negotiation test của exporter.
- Body parser test tương thích.
- Staging target `up` và known metric names.
- Query/rule canaries, nhất là histogram/UTF-8 cases.

Sau change:
- `lastError` rỗng, `health=up` trên mọi relevant replicas.
- `up=1` qua nhiều scrapes, không chỉ một lần.
- `scrape_samples_scraped` và post metric relabel samples hợp baseline.
- Business metrics/recording rules/alerts đúng.
- Error rate, queue/TSDB metrics và sample freshness bình thường.
- Logs không còn parser/content type errors.
- Rollback và residual issues được ghi rõ.

### 16.9. Bước 8 — Khi rollback cũng không đưa dữ liệu cũ trở lại

Nếu exporter đã fail scrape 15 phút, rollback làm `up` trở lại 1 nhưng không thể tự tạo lại 15 phút metrics chưa thu. Time series có thể có gaps và rule evaluation/alerts đã bỏ lỡ.

Ghi data gap/SLO impact trong incident, đánh giá alert policy, và dùng backups/remote ingestion chỉ khi có đường phục hồi được phê duyệt với data provenance rõ.

### 16.10. Mẫu báo cáo after-action

~~~text
Incident ID:
UTC timeline:
Affected Prometheus/exporters/namespace:
Actual request Accept/Accept-Encoding:
Actual response Content-Type/Content-Encoding:
HTTP status, body framing, parser diagnostics:
Discovery vs scrape vs ingest impact:
Metric/query/alerting impact:
Root cause layer:
Mitigation (fallback? protocol preference? exporter patch?):
Canary/readback evidence:
Rollback and data gaps:
Permanent fix + owner + deadline:
~~~

Báo cáo phải có cả **protocol evidence** và **business-metric evidence**; không đóng incident chỉ vì HTTP status 200.


## 17. Lab an toàn: tái hiện lỗi negotiation và chứng minh phương án sửa

### 17.1. Mục tiêu lab

Giả sử có một **exporter thử nghiệm**, không phải production, ở địa chỉ `127.0.0.1:9102` và một Prometheus lab riêng ở `127.0.0.1:9090`. Lab giúp xác nhận:

- Khi `Accept` khác nhau, exporter chọn Content-Type nào.
- Header response có đúng body grammar và version không.
- Vì sao Prometheus v3 fail khi header thiếu.
- Khi nào fallback text 0.0.4 giúp được và khi nào không.
- `promtool` kiểm được gì, và vì sao phải kiểm HTTP headers riêng.
- Cách xác minh `up` và business metric sau sửa.

Không chạy các negative fixtures trên production exporter đang phục vụ cảnh báo thật. Các lệnh bên dưới **chỉ minh họa**; trong nhiệm vụ viết bài không có process/server nào được khởi chạy.

### 17.2. Bộ dữ liệu A — Prometheus text 0.0.4 hợp lệ

Response mong đợi:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain;version=0.0.4; charset=utf-8

# HELP lab_events_total Total lab events since process start.
# TYPE lab_events_total counter
lab_events_total{kind="ok"} 17
lab_events_total{kind="error"} 2
~~~

Body phải có LF sau dòng `lab_events_total{kind="error"} 2`. Nếu thực sự đúng grammar và Prometheus được phép nhận text 0.0.4, target phải qua phần format/parser; thành công cuối còn phụ thuộc scrape limits, identity và TSDB ingest.

### 17.3. Bộ dữ liệu B — Header bị thiếu, body không đổi

~~~http
HTTP/1.1 200 OK

# HELP lab_events_total Total lab events since process start.
# TYPE lab_events_total counter
lab_events_total 19
~~~

Đây là kiểu exporter legacy. Với Prometheus 3.x không có fallback, target có thể DOWN vì **missing Content-Type**. Nếu dùng:

~~~yaml
scrape_configs:
  - job_name: lab-legacy
    fallback_scrape_protocol: PrometheusText0.0.4
    static_configs:
      - targets: ["127.0.0.1:9102"]
~~~

trong một **Prometheus lab riêng**, có thể giải quyết lỗi **header thiếu** nếu body đúng text 0.0.4. Nhưng fix tốt hơn vẫn là exporter trả Content-Type chính xác; không coi fallback là license để chấp nhận mọi response.

### 17.4. Bộ dữ liệu C — Header OpenMetrics nhưng thiếu EOF

~~~http
HTTP/1.1 200 OK
Content-Type: application/openmetrics-text;version=1.0.0

# HELP lab_events Total lab events.
# TYPE lab_events counter
lab_events_total 19
~~~

Nếu thiếu `# EOF` cuối, đây là **OpenMetrics stream không hoàn chỉnh**, không được chữa bằng fallback khi header OM1 đã hợp lệ. Sửa exporter thêm EOF đúng, hoặc sửa proxy truncation nếu stream bị cắt.

### 17.5. Bộ dữ liệu D — Request Accept chọn nhánh serializer khác

Giả sử cùng exporter test:

| Request | Response | Kỳ vọng |
|---|---|---|
| `Accept: text/plain;version=0.0.4` | Text body + đúng Content-Type | PASS |
| `Accept: application/openmetrics-text;version=1.0.0` | OM1 body + EOF | PASS |
| `Accept: application/vnd.google.protobuf;...` | Protobuf delimited đúng header | PASS nếu exporter hỗ trợ |
| Không có Accept | Exporter chọn default format | Cần xác nhận |
| Accept gồm q-values với OM1 ưu tiên | Exporter chọn OM1 nếu hỗ trợ | Cần kiểm OM1 code path |

Một test chỉ gọi `curl /metrics` không có Accept có thể pass, trong khi Prometheus ưu tiên OM1/protobuf và rơi vào nhánh serializer chưa được test.

### 17.6. Bước 1 — Thu GET status và headers

~~~bash
curl --fail --silent --show-error \
  --dump-header /tmp/lab-metrics.headers \
  --output /tmp/lab-metrics.body \
  'http://127.0.0.1:9102/metrics'
~~~

Kiểm MIME, version, encoding, redirects và byte count. Nếu HEAD bị 405, không đánh dấu fail khi GET vẫn đúng — Prometheus dùng GET.

### 17.7. Bước 2 — Kiểm 0.0.4 body bằng promtool

~~~bash
curl --fail --silent --show-error \
  -H 'Accept: text/plain;version=0.0.4' \
  'http://127.0.0.1:9102/metrics' \
  | promtool check metrics --extended
~~~

Đọc warnings và exit code. Song song kiểm `Content-Type` response bằng GET request riêng, vì promtool chỉ nhận body. Một dữ liệu có label `request_id` mỗi request có thể parser PASS nhưng vẫn vi phạm cardinality contract.

### 17.8. Bước 3 — Kiểm nhánh OM1

~~~bash
curl --fail --silent --show-error \
  -H 'Accept: application/openmetrics-text;version=1.0.0;escaping=allow-utf-8' \
  --dump-header /tmp/lab-om.headers \
  --output /tmp/lab-om.body \
  'http://127.0.0.1:9102/metrics'
~~~

Nếu nhận OM1, đọc tail body và xác nhận `# EOF`, TYPE/UNIT, expected metric family và labels. Nếu nhận text 0.0.4 vì exporter không hỗ trợ OM1, phải xem protocol list thực có cho phép và body có hợp format tự công bố hay không.

### 17.9. Bước 4 — So gzip/identity

~~~bash
curl --fail --silent --show-error \
  --compressed \
  'http://127.0.0.1:9102/metrics'
~~~

~~~bash
curl --fail --silent --show-error \
  -H 'Accept-Encoding: identity' \
  'http://127.0.0.1:9102/metrics'
~~~

Nếu chỉ một response lỗi, ghi body bytes/headers và điều tra middleware compression. Một lỗi HTTP/gzip xảy ra trước exposition parser.

### 17.10. Bước 5 — Query Prometheus lab sau scrape

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

~~~promql
up{job="lab-legacy"}
~~~

~~~promql
scrape_samples_scraped{job="lab-legacy"}
~~~

~~~promql
lab_events_total
~~~

~~~promql
rate(lab_events_total[5m])
~~~

`rate()` cần đủ samples trong window và dữ liệu là counter cumulative thật. Nếu chỉ một lần scrape, query rate có thể trả no-data; đây **không phải bằng chứng giao thức hỏng**.

### 17.11. Bước 6 — Thử fallback có kiểm chứng trong lab

Với một test exporter cố tình thiếu Content-Type:

1. Xác nhận raw body đúng text 0.0.4.
2. Chạy Prometheus lab không có `fallback_scrape_protocol`, ghi target lastError.
3. Sửa **chỉ config của lab** để thêm fallback text 0.0.4, validate/rollout.
4. So `up`/business metrics, không chỉ HTTP status.
5. Gỡ fallback, sửa exporter trả header chuẩn.
6. Kiểm lại `up`/body/parser sau khi bỏ fallback.
7. Ghi lại test case tránh regression khi nâng Prometheus.

Không cần dùng API admin/lifecycle phá hủy, xóa TSDB hoặc thay config production trong lab này.

### 17.12. Mẫu biên bản lab

~~~text
Date UTC:
Prometheus version / promtool version:
Exporter version / client library:
Target URL, auth and network vantage point:
Actual Accept, Accept-Encoding:
HTTP status, Content-Type, Content-Encoding:
Body format/version, LF/EOF, byte count:
Parser/linter result:
Fallback setting, if any:
Targets health/lastError:
Business metric presence and type:
PromQL/rules impact:
Result PASS / FAIL / UNKNOWN:
Owner / next actions:
~~~

Một lab đạt khi người học chỉ ra chính xác **tầng lỗi**, **sửa đúng tầng**, và có bằng chứng **scrape thành công và dữ liệu nghiệp vụ đúng**. Nếu chỉ có screenshot text trong browser, kết luận phải là **UNKNOWN**.

## 18. Tình huống vận hành: lỗi giống nhau trên dashboard, nguyên nhân khác nhau

### 18.1. Tình huống A — Sau nâng Prometheus v2→v3, hàng loạt legacy exporters DOWN

**Triệu chứng:** Grafana báo no-data, Targets `lastError` nhắc Content-Type, các exporter vẫn trả text metrics khi curl.

**Nguyên nhân:** Prometheus v3 không còn mặc định đoán text khi HTTP `Content-Type` vắng/sai.

**Khắc phục:** Kiểm/đổi headers ở exporter hoặc proxy. Nếu chưa sửa kịp, dùng fallback text0.0.4 có review trên các jobs đã xác nhận body đúng; bổ sung test Content-Type và thời hạn xóa workaround.

### 18.2. Tình huống B — Pod A UP, Pod B DOWN sau client-library update

**Triệu chứng:** Cùng Kubernetes Service, nhưng những targets trỏ đến Pod B fail parser khi Accept OM1, còn A text0.0.4 vẫn up.

**Nguyên nhân:** Phiên bản serializer khác nhau; B thiếu `# EOF` hoặc phát metadata OpenMetrics sai.

**Khắc phục:** Test từng Pod với cùng Accept/Content-Type, rollback B hoặc sửa thư viện; canary trước full rollout. Không đổi global protocols chỉ để cứu B.

### 18.3. Tình huống C — Bật native histogram scraping thì target DOWN

**Triệu chứng:** Trước đây text path pass, sau bật `scrape_native_histograms` target fail với protobuf decoding error.

**Nguyên nhân:** Protocol priority có thể đưa `PrometheusProto` lên đầu, kích hoạt nhánh protobuf không đúng length-delimited framing hoặc client bug.

**Khắc phục:** Kiểm response Content-Type/protobuf bytes, exporter version; fix framing. Trong lúc mitigations có thể prefer text có chủ đích trên job sau đánh giá tác động native histograms.

### 18.4. Tình huống D — Ingress trả trang đăng nhập HTTP 200

**Triệu chứng:** Curl thấy HTML, Prometheus báo unsupported media type.

**Nguyên nhân:** Auth proxy redirect hoặc error handling thay vì metrics.

**Khắc phục:** Xác minh `scrapeUrl` và redirect chain, cấu hình identity/mTLS/route đúng. Không public endpoint thiếu xác thực để “cho Prometheus scrape”.

### 18.5. Tình huống E — Gzip lỗi, identity thành công

**Triệu chứng:** `--compressed` trả decompression error, request `Accept-Encoding: identity` nhận text hợp lệ.

**Nguyên nhân:** Middleware gzip/body bị cắt, `Content-Encoding` không đồng bộ.

**Khắc phục:** Sửa compression/proxy, kiểm chunked/Content-Length/timeout. Không đổi `fallback_scrape_protocol`.

### 18.6. Tình huống F — OpenMetrics body hợp lệ nhưng header bị đổi

**Triệu chứng:** Upstream nhận OM1 + `# EOF`; sau gateway, `Content-Type: text/plain;version=0.0.4`.

**Nguyên nhân:** Header rewrite trong reverse proxy.

**Khắc phục:** Bảo toàn upstream Content-Type hoặc đồng bộ serializer/negotiation. Test qua **đường Prometheus thực truy cập**, không chỉ localhost upstream.

### 18.7. Tình huống G — Header Protobuf nhưng body là JSON

**Triệu chứng:** Binary decoder fail, người vận hành thấy JSON error message nếu in body.

**Nguyên nhân:** Exporter catch-all HTTP error handler hoặc wrong endpoint đang ghi Content-Type protobuf cho JSON.

**Khắc phục:** Sửa handler trả đúng status/media type, không giả mạo protobuf. Kiểm URL/headers/routing sau fix.

### 18.8. Tình huống H — Target UP nhưng error-rate alert no-data

**Triệu chứng:** `up=1`, `scrape_samples_scraped` tăng, query `http_requests_total{status="500"}` không còn.

**Nguyên nhân:** SDK đổi label `status` → `status_code`, hoặc metric relabel drop. **Không phải Content-Type**.

**Khắc phục:** Check raw vs ingested labels, update metric contract/rules với migration plan, canary alert.

### 18.9. Tình huống I — Target DOWN do `sample_limit` khi tăng cardinality

**Triệu chứng:** `/metrics` parse PASS; target lastError nhắc sample limit.

**Nguyên nhân:** Label `request_id` hoặc `raw_path` tạo quá nhiều samples sau rollout.

**Khắc phục:** Sửa instrumentation/label policy trước khi nới limits có capacity approval. `Content-Type` đã đúng không giúp vượt sample limit.

### 18.10. Tình huống J — UTF-8 escaping làm tên metric biến mất

**Triệu chứng:** Exporter phát `http.server.duration`, nhưng TSDB chỉ có `http_server_duration` sau đổi validation/escaping scheme. Dashboard query old name no-data.

**Nguyên nhân:** Translation/escaping, có thể collision, không phải parser/HTTP failure.

**Khắc phục:** Đọc actual TSDB names, cấu hình schemes có kiểm chứng, test name collisions và migrate PromQL/rules. Không dùng PromQL `or vector(0)` che missing names.

### 18.11. Tình huống K — Lỗi chỉ trên một Prometheus HA replica

**Triệu chứng:** Grafana query qua một server luôn up, qua server kia targets fail.

**Nguyên nhân:** Hai Prometheus instances chạy versions/`scrape_protocols`/native histogram configs khác nhau, gửi Accept khác nhau đến cùng exporter.

**Khắc phục:** Đọc runtime config/version trên cả hai instances, test exporter các protocol branches, thực hiện upgrade có kiểm soát và giữ SLO during migration.

### 18.12. Tình huống L — Không có target, người dùng cứ sửa Content-Type

**Triệu chứng:** `/api/v1/targets?state=any` không thấy exporter cần quan sát.

**Nguyên nhân:** ServiceMonitor/PodMonitor selector, namespace/port/path hoặc target relabel; exporter có thể chưa từng được HTTP GET.

**Khắc phục:** Kiểm discovery, CRD/Service/Pod selectors, Operator generated config. Không đổi exporter response headers khi chưa có request đến nó.

### 18.13. Tình huống M — Explicit timestamps gây TSDB lỗi

**Triệu chứng:** Parser text pass, nhưng Prometheus báo out-of-order/out-of-bounds; samples không xuất hiện ở hiện tại.

**Nguyên nhân:** Exporter dùng epoch **seconds** nơi Prometheus text 0.0.4 yêu cầu **milliseconds**, hoặc nhiều writers/xung đột series.

**Khắc phục:** Bỏ explicit timestamp nếu không cần; nếu cần, dùng đúng milliseconds và đảm bảo ordering/identity. Đây là ingest semantics, không phải Content-Type mismatch.

### 18.14. Tình huống N — OpenMetrics 2.0 bị parse bằng fallback 0.0.4

**Triệu chứng:** Exporter nâng sang OM2 experimental, scraper chưa hỗ trợ, fallback 0.0.4 có thể bỏ metadata hoặc fail composite histogram.

**Nguyên nhân:** Format không tương thích, không phải một thiếu sót header đơn giản.

**Khắc phục:** Quay về OM1/Prometheus text được hỗ trợ, hoặc đồng bộ phiên bản/feature gate OM2 ở lab. Không tuyên bố fallback biến OM2 thành 0.0.4.

### 18.15. Tình huống O — `promtool` PASS nhưng scrape Prometheus 3.x DOWN

**Triệu chứng:** `cat metrics.txt | promtool check metrics` thành công, Targets vẫn báo unsupported Content-Type.

**Nguyên nhân:** Promtool đọc **body** không đọc HTTP response headers; header có thể thiếu hoặc bị proxy sửa.

**Khắc phục:** Test HTTP GET + headers và loaded scrape config. Parse PASS chỉ xác nhận body theo khả năng tool.

### 18.16. Bảng lỗi → nguồn gốc → cách tiếp cận

| Quan sát | Nghi ngờ chính | Không nên làm |
|---|---|---|
| Missing Content-Type | Exporter/proxy header | Tắt tất cả scrape limits |
| Content-Type text/html | Login/error/đường dẫn | Chỉnh histogram buckets |
| Header OM1, thiếu EOF | Serializer/truncation | Ép parser proto |
| Header Proto, invalid bytes | Framing/client-lib | Pipe binary vào text linter |
| Gzip checksum/header mismatch | Compression middleware | Dùng rate() để sửa |
| Parse HELP/TYPE/label error | Exposition grammar | Tăng timeout mặc định |
| Only v3 fails, v2 passed | Strict Content-Type upgrade | Thay PromQL |
| Only native hist scrape fails | Protocol priority/proto | Xóa TSDB |
| `up=1`, metric tên đổi | Escaping/translation | Bật fallback |
| `up=1`, count thấp | Metric relabel/lazy init | Mở public metrics |
| `up=0`, sample_limit exceeded | Cardinality/limits | Đổi Content-Type |
| Missing target | Discovery/Monitor selection | Chỉnh exporter HELP |
| Load balancer flaps | Replica/version differences | Cố drop label instance |
| Timestamp out-of-order | Ingest/identity/time | Xóa `# EOF` |

### 18.17. Điều người trực ca cần ghi nhớ

Cùng symptom `up=0`/Grafana no-data có thể bắt nguồn từ **headers, body, network, compression, limits hay ingest**. Cách duy nhất để chẩn đoán chắc chắn là đối chiếu **request thực → response thực → parser/TSDB diagnostics → PromQL impact**, trước khi chọn nơi sửa. Khi không có đủ thông tin, ghi **UNKNOWN**, không ghi PASS chỉ vì curl in được vài dòng số.


## 19. Bài tập kiểm tra hiểu biết (24 câu, có đáp án)

### Bài A — Ai đặt Accept và Content-Type?

Trong một scrape, Prometheus gửi `Accept` chứa OpenMetrics và text. Ai quyết định `Content-Type` response?

**Đáp án:** Exporter/HTTP server (và proxy có thể can thiệp) gửi `Content-Type` tương ứng với body **thực tế** mà nó chọn. `Accept` là lời đề nghị có các ưu tiên; không có nghĩa response phải chọn phần tử đầu tiên.

### Bài B — HTTP 200 có đủ không?

Exporter trả `200 OK` và `Content-Type: application/json`, body chứa một object JSON hợp lệ. Prometheus có thể scrape như Prometheus text không?

**Đáp án:** Không. JSON không thuộc những định dạng scrape exposition trong bảng. Cần sửa endpoint/handler để trả đúng media type và body, không đổi PromQL.

### Bài C — Prometheus v3 fail, v2 trước đó vẫn chạy

Một exporter trả text 0.0.4 hợp lệ nhưng thiếu `Content-Type`. Vì sao Prometheus 3.x target DOWN?

**Đáp án:** Prometheus 3.x chặt hơn về response Content-Type; thiếu/invalid/unsupported header làm scrape fail nếu không có `fallback_scrape_protocol` thích hợp. Sửa header ở exporter/proxy là hướng lâu dài.

### Bài D — Điều kiện dùng fallback

Một legacy exporter không gửi header nhưng body chắc chắn đúng Prometheus text 0.0.4. Có thể cân nhắc config nào?

**Đáp án:** `fallback_scrape_protocol: PrometheusText0.0.4` ở job có scope hẹp, sau validate/test/approval. Đây là workaround; không chữa malformed body, 401 hoặc gzip errors.

### Bài E — Fallback có thể parse JSON?

Một target trả `Content-Type: application/json` cùng body JSON. Đặt fallback `PrometheusText0.0.4` có tự chuyển JSON thành metrics?

**Đáp án:** Không. Fallback chỉ chọn parser khi Content-Type invalid; body vẫn phải đúng parser đã chọn. JSON không phải Prometheus text 0.0.4.

### Bài F — Chọn protocol theo q-values

`Accept` có `application/openmetrics-text;q=0.9` và `text/plain;q=0.5` (với các version params thích hợp). Exporter chỉ hỗ trợ text0.0.4. Nó có thể chọn text không?

**Đáp án:** Có, nếu text0.0.4 nằm trong các lựa chọn client cho phép và exporter phục vụ body/header đúng. q cao nhất không buộc server hỗ trợ định dạng đó.

### Bài G — Tên protocol trong YAML

Trong `scrape_protocols`, nên viết `application/openmetrics-text` hay `OpenMetricsText1.0.0`?

**Đáp án:** `OpenMetricsText1.0.0` là enum config. `application/openmetrics-text;version=1.0.0` là response Content-Type. Không thay thế chúng trực tiếp.

### Bài H — OpenMetrics thiếu `# EOF`

Header response là `application/openmetrics-text;version=1.0.0` nhưng không có `# EOF` ở cuối. Lỗi nằm đâu?

**Đáp án:** OpenMetrics body không hoàn chỉnh hoặc bị truncate; sửa serializer/proxy/network. Không coi marker này là tùy chọn cho OM1, và fallback không sửa được body thiếu EOF.

### Bài I — Prometheus text 0.0.4 có cần `# EOF`?

Một exporter trả `text/plain;version=0.0.4` và body kết thúc bằng LF, nhưng không có `# EOF`. Có hỏng không?

**Đáp án:** Không vì chỉ thiếu `# EOF`. Prometheus text 0.0.4 **không yêu cầu** marker đó. Các yêu cầu HELP/TYPE/labels/sample/ending LF khác vẫn phải được thỏa.

### Bài J — Content-Encoding khác Content-Type?

Response ghi `Content-Type: text/plain;version=0.0.4` và `Content-Encoding: gzip` nhưng body là plaintext chưa nén. Sự cố do gì?

**Đáp án:** Header encoding/body mismatch, giải nén sẽ lỗi trước parser. Sửa server/proxy compression; không đổi `# TYPE` hoặc fallback.

### Bài K — Protobuf cần framing nào?

Exporter trả `application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited` nhưng body là một protobuf message thiếu length prefix. Có hợp scrape format không?

**Đáp án:** Không. Prometheus protobuf exposition dùng các `MetricFamily` messages với độ dài varint **length-delimited**. Cần serialize đúng framing.

### Bài L — Protobuf và OTLP có cùng nghĩa không?

Một app gửi protobuf OTLP HTTP/gRPC bytes tới `GET /metrics`, Content-Type đổi thành PrometheusProto. Scraper có tự hiểu không?

**Đáp án:** Không. OTLP, Remote Write và Prometheus MetricFamily exposition có schemas/transports khác; cùng từ “protobuf” không làm tương thích.

### Bài M — Vì sao bật native histogram làm thay serializer?

Trước `scrape_native_histograms: false` target dùng text; sau bật true, nó ưu tiên protobuf và fail. Điều tra gì?

**Đáp án:** Default `scrape_protocols` có thể đưa `PrometheusProto` lên đầu khi scrape native histograms; xác minh actual Accept, Content-Type, binary framing và client library. Sửa protobuf branch hoặc chọn mitigation text có đánh giá ảnh hưởng.

### Bài N — Curl không có Accept thành công, Prometheus fail

`curl http://exporter/metrics` nhìn đúng, nhưng Prometheus scrape báo parser error. Vì sao?

**Đáp án:** Curl mặc định có `Accept`/`Accept-Encoding` khác. Prometheus có thể kích hoạt nhánh OM/protobuf/gzip chưa được test; tái hiện request với actual Accept/q/encoding và xem headers/body.

### Bài O — HEAD và GET khác nhau

`curl -I /metrics` trả 405, nhưng Prometheus GET scrape thành công. Có cần đánh dấu exporter DOWN không?

**Đáp án:** Không; `curl -I` dùng HEAD, còn scrape dùng GET. Một exporter có thể không hỗ trợ HEAD mà vẫn làm việc bình thường; kiểm GET.

### Bài P — Help/Type duplicate

~~~text
# TYPE worker_jobs_total counter
# TYPE worker_jobs_total gauge
worker_jobs_total 7
~~~

Thêm `fallback_scrape_protocol` có sửa được không?

**Đáp án:** Không. Đây là duplicate/type conflict trong exposition body; cần sửa registry/serializer của exporter.

### Bài Q — Sai timestamp nhưng parse PASS

Exporter đặt explicit timestamp `1735689600` vì tưởng là Unix seconds trong Prometheus text 0.0.4. Vấn đề?

**Đáp án:** Định dạng này kỳ vọng Unix **milliseconds**; timestamp bị đặt sai thời gian, gây sample out-of-bounds/stale hoặc no-data. Không phải lỗi Content-Type.

### Bài R — UTF-8 escaping collision

Metrics nguồn là `a.b` và `a_b`, khi dùng scheme underscores có thể cùng thành `a_b`. Đây là lỗi gì?

**Đáp án:** Name translation collision, cần xử lý schema/naming/escaping strategy. Nó khác với missing HTTP Content-Type; có thể làm duplicate series hoặc sai query.

### Bài S — Target UP nhưng business metric biến mất

`up=1` và `scrape_samples_scraped` có số dương, nhưng `api_requests_total` không có trong TSDB. Có nên bật fallback không?

**Đáp án:** Không vội. Kiểm metric relabeling, metric family lazy init, names/labels đổi, datasource/query. Fallback chỉ liên quan header invalid, trong khi scrape có thể đã thành công.

### Bài T — `sample_limit` exceeded

Target xuất valid metrics text 40.000 samples, job `sample_limit:20000`, `up=0`. Thay Content-Type sang OM1 có bảo đảm fix không?

**Đáp án:** Không. Lỗi là số samples vượt giới hạn, không phải format. Kiểm label/cardinality trước khi nới limit có capacity review.

### Bài U — Một exporter có nhiều replicas

Pod A trả text0.0.4 đúng, Pod B trả OM1 thiếu EOF. Load balancer đổi qua hai Pods gây flapping. Hướng xử lý?

**Đáp án:** Test từng Pod dưới cùng Accept, sửa/rollback serializer ở B, scrape per-instance/giữ target identity. Không đổi PromQL để che `up` dao động.

### Bài V — Không thấy target trong `activeTargets`

Operator chưa chọn ServiceMonitor, Prometheus chưa bao giờ GET exporter. Có nên sửa Content-Type?

**Đáp án:** Chưa. Kiểm selectors/namespace/port path và generated config trước, vì lỗi nằm ở discovery.

### Bài W — Query name đổi sau migration

Exporter/Prometheus chuyển từ underscores sang UTF-8 name; `rate(http_server_requests_total[5m])` trống nhưng `{"http.server.requests"}` có data. Parser đã hỏng?

**Đáp án:** Không nhất thiết. Tên đã thay do escaping/naming, cần cập nhật metric contract/PromQL/rules, kiểm type/temporality và tránh collision. Dạng query UTF-8 phải đúng syntax và tên thực.

### Bài X — Chọn bước xử lý đầu tiên

Targets có `lastError` kiểu “unsupported Content-Type”, exporter/Ingress vừa thay đổi. Một người muốn tăng timeout, người khác muốn sửa metric relabel, người thứ ba muốn thu GET response headers/body từ network path thật. Chọn ai?

**Đáp án:** Người thứ ba. Phải xác nhận HTTP status, actual `Content-Type`, `Accept` và body format trước khi chọn sửa exporter/proxy hoặc fallback có scope. Chỉ sau đó mới kiểm sample/label limits và business metrics; không có bằng chứng timeouts hay metric relabel là nguyên nhân đầu.


## 20. Checklist production, ma trận quyết định và tài liệu tham khảo

### 20.1. Trước khi nâng Prometheus/Exporter

- [ ] Biết **Prometheus version** đang chạy và version target sau nâng.
- [ ] Inventory exporter/client library versions, kể cả hai phiên bản đang cùng tồn tại trong rolling deployment.
- [ ] Ghi rõ mỗi exporter hỗ trợ `PrometheusText0.0.4`, `PrometheusText1.0.0`, `OpenMetricsText0.0.1`, `OpenMetricsText1.0.0`, `PrometheusProto` theo phiên bản thật.
- [ ] Có test HTTP GET `/metrics` và xác nhận **Content-Type** luôn tồn tại/đúng.
- [ ] Với OM1, serializer có `# EOF` và metadata/counter naming đúng.
- [ ] Với protobuf, decoder kiểm đúng length-delimited `MetricFamily`.
- [ ] Không mặc định OpenMetrics 2.0 experimental được cả exporter và scraper hỗ trợ.
- [ ] Đã đọc Prometheus 3.x migration note về Content-Type chặt hơn so với v2.
- [ ] Có baseline `up`, sample counts, business metric names, labels và rule/alert state.
- [ ] Có canary để kiểm cả text/OM/proto paths; không chỉ kiểm curl mặc định không Accept.
- [ ] Có rollback phiên bản exporter/client library và cấu hình Prometheus.
- [ ] Không đổi global `scrape_protocols` bất ngờ trên toàn bộ jobs.

### 20.2. Thương lượng giao thức và HTTP headers

- [ ] Xác minh `scrape_protocols` theo thứ tự ưu tiên trong **loaded config**, không chỉ Git/YAML.
- [ ] Xác minh `Accept` Prometheus thực gửi hoặc tái hiện gần đúng qua môi trường được phép.
- [ ] Exporter tuân theo lựa chọn hợp lệ và gắn `Content-Type` đúng với body.
- [ ] `Content-Type` không phải `text/html`/`application/json` của login/error handler.
- [ ] `Content-Type` đúng version params; không gửi enum `OpenMetricsText1.0.0` làm MIME.
- [ ] Với `PrometheusProto`, header có `proto=io.prometheus.client.MetricFamily;encoding=delimited`.
- [ ] `Content-Encoding` có giá trị khớp với body nén thực (gzip/identity).
- [ ] Không có proxy rewrite/strip/multiple conflicting Content-Type headers.
- [ ] HTTP status và redirect chain được quan sát qua GET, không chỉ HEAD.
- [ ] Request có đúng scheme, host, port, `metrics_path` và params.
- [ ] Cả hai nhánh gzip/identity và các replicas sau LB được kiểm tra nếu có sự cố intermittent.
- [ ] TLS/auth/cert/Service mesh routes được kiểm tra từ network vantage point của Prometheus.
- [ ] Không hardcode bearer token/cookie vào logs, shell history, CI artifacts.

### 20.3. Định dạng body và parsing

- [ ] Text 0.0.4 là UTF-8 với LF kết thúc dòng cuối.
- [ ] `# HELP`/`# TYPE` không lặp và TYPE có trước samples.
- [ ] Label values được quote và escape `\\`, `\"`, `\n`.
- [ ] Không có duplicate label key trong một sample.
- [ ] Không có duplicate metric name + normalized label pairs trong một scrape.
- [ ] Sample values và explicit timestamps đúng grammar/units.
- [ ] `NaN`/`+Inf`/`-Inf` được review về semantics, không bị coi tự động là parse error.
- [ ] OpenMetrics1 có `# EOF` cuối stream, không bị proxy truncate.
- [ ] OpenMetrics `UNIT`, created timestamps, exemplar metadata phù hợp version và type.
- [ ] Protobuf body không bị in như text và có framing length-delimited.
- [ ] Native histograms/encoding được kiểm trên stack hỗ trợ.
- [ ] UTF-8 escaping/validation scheme khớp giữa exporter và scraper.
- [ ] Không có collisions sau chuyển tên UTF-8 ↔ legacy.
- [ ] `promtool check metrics` được chạy trên đúng **text body format**, không coi nó là validator HTTP headers.
- [ ] Những fixtures lỗi thiếu header/EOF/TYPE/proto/gzip đã được kiểm trên staging.

### 20.4. Config, fallback và Operator

- [ ] `fallback_scrape_protocol` chỉ bật khi thật sự cần cho target có header thiếu/invalid đã được xác nhận body đúng.
- [ ] Mỗi fallback có owner, ticket, thời hạn và test removal.
- [ ] Không dùng fallback để chữa 401, 404, timeout, body malformed hay scrape limits.
- [ ] `scrape_native_histograms`/proto priority được review trước khi thay format.
- [ ] `enable_compression` được kiểm khi có gzip bug; không tắt nén vô hạn như workaround.
- [ ] `body_size_limit`/`sample_limit`/label limits được đặt theo capacity, không theo cách “càng cao càng tốt”.
- [ ] Không tùy tiện bật `metric_name_validation_scheme: legacy` hoặc `metric_name_escaping_scheme: underscores` trước migration test.
- [ ] ServiceMonitor/PodMonitor fields `scrapeProtocols`/`fallbackScrapeProtocol` phù hợp Operator CRD/schema và Prometheus version.
- [ ] Kiểm đúng vị trí fields trong Monitor `spec` và generated scrape config.
- [ ] Kiểm ServiceMonitor/PodMonitor target selection, namespace, named ports, path và relabeling.
- [ ] Helm/chart values đã được render; không nhầm với loaded runtime config.
- [ ] Những thay đổi được validate bằng promtool, approval và canary.
- [ ] HA replicas không được để phiên bản/protocol preferences drift ngoài kế hoạch.

### 20.5. Runtime và kiểm chứng hậu sửa

- [ ] `/api/v1/targets?state=any` cho thấy target thực, `health`/`lastError` hợp lý.
- [ ] `scrapeUrl` khớp endpoint đã test, không nhầm URL laptop với Pod route.
- [ ] `up=1` qua **nhiều chu kỳ scrape**, không chỉ một lần.
- [ ] `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling` đúng baseline.
- [ ] Series nghiệp vụ tồn tại trong TSDB với tên/labels/units đúng.
- [ ] Recording/alerting rules và Grafana dashboards còn query đúng.
- [ ] Histogram query dùng đúng classic/native representation.
- [ ] Không xuất hiện Counter resets giả do load balancer hoặc identity collision.
- [ ] Series cardinality không tăng bất thường do escaping/duplicate scrape.
- [ ] Prometheus logs không còn errors decode/protocol/ingestion tương ứng.
- [ ] Có xác nhận remote write queues và downstream data freshness khi liên quan.
- [ ] Thu đủ UTC incident evidence, quyết định sửa ở tầng nào và lý do.
- [ ] Ghi data gaps/SLO impact; rollback không tự backfill samples chưa scrape.
- [ ] Mọi thay đổi production có rollback plan, reviewer/owner và thời hạn xóa workaround.
- [ ] Raw metrics/protobuf/test artifacts được redact, quyền file/retention tuân policy.

### 20.6. Bảng quyết định nhanh khi trực ca

| Nếu thấy… | Kiểm tra gì ngay? | Không làm gì vội? |
|---|---|---|
| Prometheus 3.x báo missing Content-Type | Raw HTTP GET header, exporter/proxy | Tăng scrape timeout |
| Content-Type `text/html` | Auth/redirect/path/Ingress | Sửa TYPE/HELP |
| Content-Type OM1 nhưng thiếu EOF | Serializer hoặc truncated body | Ép fallback 0.0.4 |
| Content-Type protobuf, bytes invalid | Varint framing/client library | Pipe vào text promtool |
| Chỉ gzip fail | Encoding/compression middleware | Thay PromQL |
| `up=0`, sample limit exceeded | Cardinality/labels/limits | Đổi MIME type |
| `up=1`, series name đổi | UTF-8 escaping/OTel translation | Bật fallback |
| `up=1`, samples post relabel thấp | Metric relabeling/filter | Thay proxy |
| Một HA replica fail | Version/config/Accept drift | Đổi global settings |
| Không thấy target trong Targets | Discovery/Monitor selection | Sửa body exporter |
| Parser error TYPE/HELP/labels | Exposition serializer | Xóa TSDB |
| OpenMetrics 2.0 không được nhận | Version/feature support | Coi experimental là stable |
| Native histogram query trống | Proto/client + classic/native type | Đổ lỗi HTTP ngay |
| Curl từ laptop OK, Prometheus DOWN | Vantage point/Accept/auth | Kết luận exporter hoàn toàn tốt |

### 20.7. Những nguyên tắc cần nhớ

**1. `Accept` là đề nghị, `Content-Type` là lời xác nhận.** Cả hai phải khớp với serializer/bytes thực.

**2. Prometheus 3.x không tự mặc định đoán text khi Content-Type thiếu.** `fallback_scrape_protocol` là workaround có scope, không phải chế độ “bỏ kiểm tra format”.

**3. OpenMetrics 1.0 có `# EOF`; Prometheus text 0.0.4 thì không bắt buộc.** Protobuf dùng framing nhị phân; gzip là lớp nén độc lập với MIME.

**4. Target `up=0` chưa nói nguyên nhân.** Xem Targets `lastError` và nguyên văn request/response trước khi thay cấu hình.

**5. Target `up=1` không chứng minh SLO đúng.** Sau parse còn metric relabeling, limits, naming/labels, TSDB, PromQL, alerts.

**6. Sửa nguyên nhân tại đúng tầng và kiểm bằng canary.** Khi phải dùng fallback, ghi owner/expiry và thay exporter/proxy chuẩn để gỡ workaround.

## Tài liệu tham khảo chính thức

1. [Prometheus — Scrape Protocol Content Negotiation: Accept, q-values, MIME/version mapping](https://prometheus.io/docs/instrumenting/content_negotiation/)
2. [Prometheus — Exposition Formats: text 0.0.4, OpenMetrics, protobuf, Content-Type](https://prometheus.io/docs/instrumenting/exposition_formats/)
3. [Prometheus — Prometheus 3.0 Migration Guide: stricter Content-Type for scrape](https://prometheus.io/docs/prometheus/3.14/migration/)
4. [Prometheus — Configuration: scrape_protocols, fallback_scrape_protocol, scrape limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
5. [Prometheus — UTF-8 in Prometheus: escaping and metric_name_validation_scheme](https://prometheus.io/docs/guides/utf8/)
6. [Prometheus — UTF-8 Escaping Schemes](https://prometheus.io/docs/instrumenting/escaping_schemes/)
7. [Prometheus — OpenMetrics 2.0 Migration Guide for Client Libraries](https://prometheus.io/docs/guides/open_metrics_2_0_migration/)
8. [Prometheus — OpenMetrics 1.0 Specification](https://prometheus.io/docs/specs/om/open_metrics_spec/)
9. [Prometheus — OpenMetrics 2.0 Specification](https://prometheus.io/docs/specs/om/open_metrics_spec_2_0/)
10. [Prometheus — promtool check metrics and check config](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus — HTTP API: targets, status/config, series and querying](https://prometheus.io/docs/prometheus/latest/querying/api/)
12. [Prometheus — Jobs and Instances: up, scrape_samples_scraped, scrape duration](https://prometheus.io/docs/concepts/jobs_instances/)
13. [Prometheus — Metric Types: Counter, Gauge, Histogram, Summary](https://prometheus.io/docs/concepts/metric_types/)
14. [Prometheus — Data Model: metric name/labels identity](https://prometheus.io/docs/concepts/data_model/)
15. [Prometheus — Native Histograms Specification](https://prometheus.io/docs/specs/native_histograms/)
16. [Prometheus — Writing Exporters: proper metric semantics and exposition](https://prometheus.io/docs/instrumenting/writing_exporters/)
17. [Prometheus — Writing Client Libraries: naming/registration/serializing](https://prometheus.io/docs/instrumenting/writing_clientlibs/)
18. [Prometheus — Naming Best Practices](https://prometheus.io/docs/practices/naming/)
19. [Prometheus — Histograms and Summaries: buckets, quantiles and rate](https://prometheus.io/docs/practices/histograms/)
20. [Prometheus — PromQL Basics: selectors/lookback/staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
21. [Prometheus Operator — API Reference: ServiceMonitor/PodMonitor scrapeProtocols and fallbackScrapeProtocol](https://prometheus-operator.dev/docs/api-reference/api/)
22. [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/)
23. [OpenTelemetry Collector — Prometheus Receiver: scrape compatibility and exporter protocols](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/prometheusreceiver)
24. [Prometheus — Command-line flags: release-specific Prometheus options](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)

**Ghi chú phiên bản và kiểm chứng:** Nội dung đối chiếu tài liệu Prometheus/Prometheus Operator/OpenMetrics tại ngày 06/12/2026. Các giá trị `scrape_protocols`, thứ tự default, các flags/schemes liên quan native histograms, hỗ trợ `PrometheusText1.0.0` và OpenMetrics 2.0 có thể đổi theo release; cần xác nhận **`prometheus --version`, `promtool --help`, loaded config, actual Accept/Content-Type và CRD/schema** của cụm đang vận hành. Cấu hình, lệnh và responses trong bài là minh họa; không có thay đổi lên Prometheus production, TSDB, Kubernetes cluster hoặc remote systems nào được thực hiện khi biên soạn bài này.
