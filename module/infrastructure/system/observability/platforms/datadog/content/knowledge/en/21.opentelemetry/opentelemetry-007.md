# Phân biệt endpoint, giao thức và xác thực của từng đường gửi

Một cấu hình telemetry có thể có đúng hostname nhưng sai protocol, đúng protocol nhưng sai đường dẫn, hoặc gửi credentials của chặng cuối cho receiver nội bộ không dùng loại credentials đó. Khi đó việc đổi API key liên tục sẽ không giải quyết được lỗi thực sự.

Bài học này hướng dẫn đọc từng đường gửi vào Datadog theo bốn thông tin: ai gửi tới ai, endpoint nào, protocol nào và xác thực ở đâu. Các ví dụ tập trung vào traces, metrics và logs của OpenTelemetry; tên service, URL nội bộ và placeholder là minh họa.

## 1. Mô tả mỗi chặng bằng một hợp đồng kết nối

Không ghi chung “endpoint Datadog” cho mọi địa chỉ. Với mỗi chặng, ghi:

```text
Sender:
Receiver:
Signal:
Protocol/encoding:
Scheme, host, port, path:
Credentials/identity cần dùng:
Nguồn cấu hình có hiệu lực:
Bằng chứng gửi/nhận thành công:
```

Ví dụ:

```text
Sender: OTel SDK trong orders-api
Receiver: OTLP HTTP receiver của Agent cùng host
Signal: traces
Protocol: http/protobuf
Base endpoint: http://127.0.0.1:4318
Credentials của chặng: theo receiver local đã thiết kế
Credentials gửi Datadog: do Agent quản lý ở chặng tiếp theo
```

Hợp đồng này giúp tách lỗi ứng dụng không tới receiver khỏi lỗi receiver không tới backend. Với một Collector gateway, có thể có ba hoặc nhiều chặng; phải đọc từng chặng riêng.

## 2. Bản đồ các đường gửi thường gặp

| Đường gửi | Receiver trực tiếp | Protocol điển hình | Nơi đặt xác thực backend Datadog |
| --- | --- | --- | --- |
| Datadog SDK theo mô hình Agent truyền thống | Datadog trace Agent | Protocol SDK/Agent tương ứng, thường qua HTTP hoặc socket được hỗ trợ | Agent |
| Upstream OTel SDK tới Agent OTLP endpoint | OTLP receiver của Agent | OTLP/gRPC hoặc OTLP/HTTP được hỗ trợ | Agent |
| OTel SDK tới Collector nội bộ | OTLP receiver của Collector | OTLP theo receiver đã bật | Collector/exporter hoặc tầng cuối được thiết kế |
| Collector dùng Datadog Exporter | Datadog intake do component xử lý | Protocol do Datadog Exporter triển khai | Cấu hình Datadog Exporter |
| SDK/Collector dùng OTLP HTTP tới Datadog | Datadog OTLP intake của site/signal | OTLP HTTP theo endpoint hỗ trợ | Sender của chặng trực tiếp tới intake |

Bảng không có nghĩa mọi biến thể đều có cùng feature support hoặc deployment requirements. Một SDK có thể hỗ trợ OTel API mà chưa export OTLP theo cấu hình đang chạy. Một receiver có thể nghe traces/metrics nhưng chưa bật logs.

Đầu tiên xác định receiver thật sự, sau đó mới chọn tên biến môi trường. Không dùng một biến quen thuộc của Datadog tracer để thay cho cấu hình upstream OTel exporter.

## 3. Đường Datadog SDK tới trace Agent không phải OTLP mặc định

Trong mô hình Datadog Java tracer truyền thống, một endpoint như:

```text
DD_TRACE_AGENT_URL=http://127.0.0.1:8126
```

chỉ nơi tracer gửi tới trace Agent theo khả năng của SDK. Nó không tuyên bố 8126 là OTLP HTTP receiver.

Trong khi đó, upstream OTel exporter có thể cần:

```text
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318
```

Hai cấu hình này không hoán đổi cho nhau chỉ vì đều chứa URL HTTP. Payload và endpoint receiver khác nhau.

Datadog Agent có OTLP endpoint riêng, phải bật theo protocol và signal. Đường Agent OTLP còn có yêu cầu topology, bao gồm Agent trên host tạo dữ liệu theo mô hình hỗ trợ. Không dùng Agent trên host bất kỳ làm OTLP gateway chỉ bằng cách đổi URL. [Tài liệu Datadog Agent OTLP Endpoint](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest_in_the_agent/).

Nếu SDK hỗ trợ Unix domain socket hoặc transport khác, URI/path của socket cũng thuộc hợp đồng protocol riêng. Một socket tồn tại không làm mọi client có thể gửi mọi loại payload qua nó.

## 4. Endpoint gồm nhiều phần có ý nghĩa độc lập

Ví dụ:

```text
https://otel-gateway.internal.example:8443/v1/traces
```

| Thành phần | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| Scheme | `https` | TLS có được bật ở receiver/terminating proxy không? |
| Host | `otel-gateway.internal.example` | DNS từ nơi sender chạy có resolve đúng không? |
| Port | `8443` | Listener thật sự ở port nào? |
| Path | `/v1/traces` | Proxy/receiver có nhận đúng signal path không? |
| Protocol/encoding | OTLP HTTP Protobuf | Sender và receiver có cùng cách giải mã không? |

Cổng không tự xác định protocol. Một tổ chức có thể terminate HTTPS ở 443 rồi proxy vào receiver; một lab có thể dùng 4318 trực tiếp. Phải đọc cấu hình thực tế.

Hostname của giao diện Datadog, API quản lý và telemetry intake cũng không được mặc định là cùng endpoint. Địa chỉ mở dashboard trong trình duyệt không phải nơi exporter gửi spans.

Với site Datadog, lấy intake URL đúng từ tài liệu/site configuration. Không tự dựng một hostname bằng cách đổi vài phần của URL quen thuộc rồi dùng cùng credentials để thử.

## 5. OTLP/gRPC và OTLP/HTTP có cách định tuyến khác nhau

| Điểm | OTLP/gRPC | OTLP/HTTP |
| --- | --- | --- |
| Cách gọi | gRPC service/method theo OTLP | HTTP request tới đường signal |
| Cổng thường gặp nội bộ | 4317 | 4318 |
| Đường `/v1/traces` | Không dùng theo cách HTTP signal path | Thường là đường traces |
| Encoding | Protobuf trong gRPC | Protobuf hoặc JSON theo support |
| Cấu hình phải khớp | gRPC exporter và receiver | HTTP exporter, path, content type/encoding |

Đặt `http://` trong một gRPC target không có nghĩa exporter đã thành OTLP HTTP. Scheme thể hiện cách kết nối theo implementation; protocol vẫn là một cấu hình cần xác định rõ.

Với receiver chỉ hỗ trợ HTTP/protobuf, đổi exporter thành HTTP/JSON có thể vẫn lỗi dù port và path giữ nguyên. Support protocol phải được kiểm tra ở cả SDK/exporter và receiver của signal cụ thể.

Đặc tả OTLP exporter phân biệt protocol, endpoint và tùy chọn TLS/headers. Khi SDK có mặc định khác nhau, khai protocol tường minh giúp lần thử có thể tái lập. [Đặc tả OTLP Exporter](https://opentelemetry.io/docs/specs/otel/protocol/exporter/).

## 6. Base endpoint và signal-specific endpoint

Với exporter tuân thủ OTLP/HTTP configuration:

```text
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318
```

là base URL để dựng các đường theo signal. Còn:

```text
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://127.0.0.1:4318/v1/traces
```

là URL cụ thể của traces được dùng theo quy tắc signal-specific.

Ví dụ ánh xạ:

| Signal | URL cuối khi dùng base local ở trên |
| --- | --- |
| Traces | `http://127.0.0.1:4318/v1/traces` |
| Metrics | `http://127.0.0.1:4318/v1/metrics` |
| Logs | `http://127.0.0.1:4318/v1/logs` |

Không chép `/v1/traces` vào base URL cho mọi signal rồi kỳ vọng exporter biết ý định. Cũng không đặt trace-specific URL chỉ tới root nếu implementation sử dụng nó nguyên dạng.

Signal-specific configuration có thể ghi đè base/general configuration. Khi thay endpoint, kiểm tra còn biến traces/metrics/logs cũ ở deployment, service wrapper hoặc runtime config không. Một signal có thể tiếp tục gửi đích cũ trong khi hai signal còn lại đã đổi.

SDK tự khởi tạo bằng code không nhất thiết đọc mọi env var. Xác nhận cơ chế cấu hình của exporter đang được dùng. [Tài liệu OTLP Exporter Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/).

## 7. Ứng dụng tới Agent local: xác thực Datadog ở chặng nào?

Trong mô hình local Agent thông thường:

```text
Ứng dụng
  gửi telemetry tới receiver local đã cấu hình
       ↓
Agent
  dùng API key/site của Agent để gửi backend
       ↓
Datadog
```

Ứng dụng không cần nhét API key Datadog vào header của mọi request local chỉ để Agent chuyển dữ liệu. Receiver local phải được giới hạn theo topology và cách bảo vệ đã chọn, thay vì coi “không có Datadog API key ở app” là lý do mở cổng tự do.

Ví dụ phân tách cấu hình:

```text
Ứng dụng:
  OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
  OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318

Agent:
  OTLP HTTP receiver đang bật ở 127.0.0.1:4318
  Datadog API key lấy từ nguồn secret được quản lý
  Datadog site đúng với tài khoản
```

Đây là hợp đồng local của ví dụ, không phải cam kết rằng mọi receiver/proxy nội bộ đều không xác thực. Nếu tổ chức đặt proxy/auth ở trước receiver, ứng dụng phải đáp ứng cơ chế đó; credentials của proxy vẫn khác credentials gửi tới Datadog.

## 8. Ứng dụng tới Collector: xác thực theo receiver được thiết kế

OTLP không quy định rằng mọi Collector đều tự yêu cầu API key Datadog. Collector có thể nhận từ nguồn nội bộ, dùng TLS/mTLS hoặc authentication extension theo cấu hình.

Phân biệt:

| Cơ chế | Chứng minh điều gì? |
| --- | --- |
| TLS server certificate | Client kiểm tra danh tính server và mã hóa đường truyền theo trust config |
| mTLS | Hai bên kiểm tra certificate của nhau theo cấu hình |
| Token/OIDC hoặc authenticator khác | Receiver xác thực sender theo cơ chế được bật |
| Datadog API key ở exporter cuối | Intake Datadog xác thực chặng gửi backend |

Authentication extension của Collector cần có trong distribution, được khai báo, bật trong service và được receiver/exporter tham chiếu đúng. Khai một extension nhưng không gắn vào chặng cần bảo vệ chưa làm nó có hiệu lực. [Tài liệu Collector Authentication và TLS](https://opentelemetry.io/docs/collector/configuration/#authentication).

Không gửi API key Datadog tới một Collector chỉ vì nó là nơi nhận OTLP. Nếu receiver đang kiểm tra bearer token của tổ chức, key Datadog không thay thế được token đó. Ngược lại, token nội bộ hợp lệ không tự làm exporter cuối được Datadog chấp nhận.

## 9. Collector tới Datadog bằng Datadog Exporter

Một Collector distribution có Datadog Exporter có thể cấu hình credentials/site tại component đó:

```yaml
exporters:
  datadog/backend:
    api:
      site: ${env:DD_SITE}
      key: ${env:DD_API_KEY}
```

Đây là phần cấu hình component minh họa, chưa phải một pipeline hoàn chỉnh. Exporter phải có trong binary và được tham chiếu trong `service.pipelines`. Giá trị secret đến từ nguồn triển khai, không ghi literal key vào ví dụ.

Datadog Exporter xử lý protocol/intake tương ứng của nó. Không tự gán một OTLP `/v1/traces` URL vào field `api.site`; site là định danh khu vực được component hiểu, không phải một signal endpoint tùy ý.

Datadog vẫn hỗ trợ Datadog Exporter/Connector, đồng thời có hướng dẫn mới cho pipeline dùng OTLP HTTP exporter. Chọn cấu hình đúng với component thực tế, không trộn schema của hai exporter. [Tài liệu Configure the Datadog Exporter and Connector](https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/datadog_exporter/).

Nếu app gửi OTLP vào Collector nhưng Collector dùng Datadog Exporter ra ngoài, hai chặng dùng hai hợp đồng riêng. App không cần biết URL intake nội bộ mà Datadog Exporter sử dụng.

## 10. Gửi OTLP HTTP trực tiếp tới Datadog

Đường này có thể là SDK gửi trực tiếp hoặc Collector dùng OTLP HTTP exporter tới Datadog intake. Lấy endpoint theo site, signal và loại nguồn, vì managed platforms hoặc serverless có hướng dẫn riêng.

Cấu hình logic cho traces:

```text
Protocol: http/protobuf
Trace endpoint: <URL_OTLP_TRACES_DUNG_SITE_TU_TAI_LIEU>
Header xác thực: dd-api-key=<secret được cấp cho chặng này>
```

Ví dụ env dạng template, cần thay URL và cấp secret qua cơ chế triển khai:

```text
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=<URL_OTLP_TRACES_DUNG_SITE>
OTEL_EXPORTER_OTLP_TRACES_HEADERS=dd-api-key=<DATADOG_API_KEY>
```

Các placeholder không phải giá trị có thể chạy nguyên. Không chép secret thật vào source, URL hoặc log chẩn đoán.

Datadog OTLP traces intake yêu cầu exporter HTTP và headers phù hợp; trace metrics cũng có điều kiện cấu hình riêng, không được mặc định suy từ authentication thành công. [Tài liệu OTLP Traces Intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/traces/).

Đường trực tiếp không tự thay thế metadata enrichment, xử lý/routing và các tính năng mà Agent/Collector đang cung cấp. Kiểm tra lý do chọn đường đó cùng compatibility trước khi chuyển một workload đang vận hành.

## 11. Từng signal có thể có yêu cầu khác ngoài xác thực

| Signal | Path HTTP thường gặp của OTLP intake | Điều khác cần kiểm tra |
| --- | --- | --- |
| Traces | `/v1/traces` | Span mapping, sampling và nguồn trace metrics |
| Metrics | `/v1/metrics` | Temporality, kiểu metric và unit |
| Logs | `/v1/logs` | Record body, parsing, index/retention |

Một API key đúng chỉ xác nhận được một phần của yêu cầu. Payload vẫn có thể bị từ chối do signal, schema, kích thước hoặc semantics không được hỗ trợ.

Ví dụ direct OTLP metrics intake của Datadog hiện yêu cầu delta metrics; gửi cumulative không trở nên hợp lệ chỉ vì authentication đã qua. Đây là yêu cầu của đường intake cụ thể, không được áp máy móc cho mọi OTLP receiver nội bộ hoặc mọi pipeline Agent/Collector. [Tài liệu OTLP Metrics Intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/).

Logs cũng có xử lý body và mapping riêng. Thấy trace thành công không đủ để bật cùng cấu hình cho logs mà không kiểm tra record source, exporter và đường lưu. [Tài liệu OTLP Logs Intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/logs/).

## 12. Khi chia signal ra nhiều đích, tách headers có chủ ý

Ví dụ kiến trúc:

```text
Traces → Collector nội bộ
Metrics → Datadog direct OTLP intake
Logs → Agent local
```

Một header chung chứa Datadog API key có thể bị gửi tới cả đích nội bộ ngoài nhu cầu nếu SDK áp dụng global headers cho mọi signal. Ngược lại, một trace-specific header cũ có thể làm traces không dùng credentials vừa đổi ở mức chung.

Trước khi cấu hình, ghi bảng:

| Signal | Endpoint | Protocol | Headers/auth riêng | Nơi giữ secret |
| --- | --- | --- | --- | --- |
| Traces | Collector đã chọn | Theo receiver | Token/mTLS nếu được thiết kế | Nguồn cấu hình app |
| Metrics | Intake đúng site | Theo intake | Header Datadog tương ứng | Nguồn secret cho exporter |
| Logs | Agent local | Theo receiver | Theo hợp đồng local | Agent giữ backend key |

Đọc quy tắc override của SDK, không giả định headers luôn được merge theo ý muốn. Khi thay đổi đường gửi, loại bỏ cấu hình không còn dùng tại nguồn triển khai; không chỉ sửa một biến ở terminal thử rồi coi manifest/service đã sạch.

Không in toàn bộ environment hoặc request headers để chứng minh key được cấp. Kiểm tra sự có mặt/nguồn secret bằng công cụ quản lý phù hợp và dùng lỗi xác thực đã được làm sạch khi báo cáo.

## 13. TLS, credentials và khả năng truy cập là ba lớp khác nhau

Một kết nối có thể:

```text
Resolve DNS thành công
    ↓
Kết nối TCP thành công
    ↓
TLS handshake thành công
    ↓
Authentication/authorization được chấp nhận
    ↓
Payload được giải mã và xử lý
    ↓
Dữ liệu được lưu/tìm theo pipeline backend
```

Đạt một lớp không chứng minh các lớp sau. Server certificate hợp lệ không thay API key; API key đúng không sửa lỗi trust chain; mở port không sửa protocol hoặc signal path.

Nếu certificate không hợp lệ, kiểm tra hostname, trust store, CA và proxy TLS trong môi trường thực tế. Tắt certificate verification có thể làm phép thử trông qua được nhưng không giải quyết hợp đồng danh tính server.

Với proxy, phân biệt credentials của proxy với credentials intake. HTTP 407, 401 và 403 từ các lớp khác nhau cần được nhận diện nguồn phản hồi. Một proxy trả trang HTML cho exporter có thể gây lỗi giải mã dù hostname cấu hình trông đúng.

Các biến proxy/no-proxy và cách exporter đọc chúng phụ thuộc implementation. Kiểm tra từ process/container gửi dữ liệu, không chỉ thử bằng browser hoặc terminal có môi trường khác.

## 14. Địa chỉ nhìn từ container hoặc Kubernetes

`localhost` là loopback trong network namespace của sender. Nó không mặc định là node, container Agent hoặc Collector khác.

Ví dụ:

| Sender/receiver | Địa chỉ cần giải thích |
| --- | --- |
| App và receiver cùng namespace phù hợp | Loopback có thể đúng |
| Hai container cùng mạng riêng | DNS/container service có thể resolve và tới được |
| App pod tới Node Agent | Endpoint của Agent cùng node theo mô hình hỗ trợ |
| App tới Collector gateway | Service/DNS cùng TLS/auth thiết kế cho gateway |
| Collector tới Datadog | Intake đúng site và egress từ Collector |

Không thay hostname backend vào `DD_AGENT_HOST` rồi coi upstream OTel exporter đã được cấu hình. Không đặt API key trên container app nếu component gửi backend thực tế là Collector mà Collector chưa nhận secret.

Vẽ đường mạng từng chặng trước khi đổi firewall hoặc credentials. Nếu receiver chỉ bind loopback trong container A, container B sẽ không truy cập được qua DNS A chỉ bằng việc biết đúng port.

## 15. Chẩn đoán theo lỗi và tầng

| Biểu hiện | Nhóm nguyên nhân cần kiểm tra |
| --- | --- |
| DNS lookup failure | Hostname, DNS scope, network namespace |
| Connection refused | Không có listener, sai bind/port hoặc process |
| Timeout | Network route/policy, proxy, overload hoặc đích không tới được |
| TLS handshake/certificate error | Scheme, hostname, CA/trust và proxy TLS |
| HTTP 404 | Path, reverse proxy route, sai endpoint/receiver |
| HTTP 415 hoặc decode error | Content type/encoding/protocol không khớp |
| gRPC UNIMPLEMENTED | Sai service/receiver hoặc gRPC tới đích không cung cấp phương thức cần dùng |
| HTTP 401/403 hoặc gRPC authentication error | Credentials/quyền/site hoặc lớp proxy/auth phía trước |
| HTTP 413 | Payload quá lớn, cần xem batch/limit của intake |
| HTTP 429 | Giới hạn/rate/khả năng tiếp nhận và retry policy |
| Thành công nhưng dữ liệu thiếu | Partial success, mapping, filtering, sampling, retention hoặc query scope |

Không đổi key để chữa 404 hoặc 415. Không retry vô hạn lỗi cấu hình/xác thực chỉ để chờ nó tự hết. Khoanh đúng tầng và lấy thông tin đã làm sạch: endpoint không chứa secret, protocol, status, sender/receiver version cùng timestamp.

OTLP response cũng có thể biểu diễn partial success. Một response thành công ở transport không tự bảo đảm mọi record đã được chấp nhận và có thể tìm ngay. Đọc thông tin rejected records hoặc thông điệp liên quan nếu exporter cung cấp.

## 16. Một kế hoạch kiểm chứng có thể tái lập

Dùng môi trường lab hoặc phạm vi được chọn, tạo telemetry giả có danh tính riêng và thời điểm rõ:

1. Chốt một signal và một đường gửi.
2. Ghi hợp đồng endpoint/protocol/auth của từng chặng.
3. Xác nhận receiver và exporter config hiệu lực.
4. Tạo một request/measurement/log event hợp lệ bằng SDK được hỗ trợ.
5. Đối chiếu diagnostics phía gửi và phía nhận trong cùng cửa sổ.
6. Tìm dữ liệu cuối theo service/env/version, kiểm tra nội dung và metadata.
7. Mở rộng từng signal, kiểm tra override và không tạo đường gửi trùng.

Có thể dùng các ca lỗi có kiểm soát để học:

| Ca lab | Kỳ vọng học được |
| --- | --- |
| HTTP exporter trỏ gRPC port | Nhận diện protocol mismatch |
| Trace-specific URL thiếu signal path | Phân biệt base và exact endpoint |
| Collector receiver yêu cầu token nhưng client thiếu | Xác thực chặng nội bộ khác backend |
| Exporter cuối thiếu secret Datadog | Lỗi backend auth dù receiver đã nhận |

Không dùng `curl GET /` làm bằng chứng exporter gửi OTLP hợp lệ. Một lệnh kiểm tra listener không có payload đúng chỉ đo một phần đường đi. Tương tự, không tạo log chứa key để kiểm tra correlation.

## 17. Mẫu ghi cấu hình theo chặng

Mẫu phân tích, không phải schema API hoặc cấu hình Collector:

```yaml
hop:
  sender: orders-api-otel-sdk
  receiver: local-agent-otlp-http
  signal: traces
  protocol: http/protobuf
  endpoint_kind: base-url
  endpoint: http://127.0.0.1:4318
  backend_credentials_owner: datadog-agent
  sender_secret_reference: none-for-this-lab-hop
  evidence:
    receiver_config: verified
    sdk_export: pending-verification
    backend_search: pending-verification
```

Nếu có Collector, tạo bản ghi khác cho chặng Collector → backend. Nếu có mTLS hoặc token, ghi tham chiếu secret/certificate và owner, không ghi material bí mật.

Mẫu này giúp review thay đổi endpoint mà không vô tình gộp thêm thay đổi protocol hoặc credentials. Nó cũng chỉ rõ phần nào đã được chứng minh, phần nào mới là ý định cấu hình.

## 18. Các nhầm lẫn thường gặp và bài thực hành

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| Mọi URL HTTP đều nhận cùng telemetry | Payload/protocol/path phải khớp receiver |
| 8126 là OTLP mặc định | Agent OTLP có receiver riêng theo cấu hình |
| Có OTel API nghĩa đang dùng OTLP | API và transport là hai lựa chọn |
| API key phải đặt ở mọi ứng dụng | Nó nằm ở component gửi backend theo đường đã chọn |
| Token Collector thay được key Datadog | Hai cơ chế cho hai chặng khác nhau |
| HTTPS nghĩa đã đủ xác thực ingest | TLS và intake credentials có trách nhiệm khác |
| Site là một signal URL | Component `site` và endpoint cụ thể có semantics khác |
| Đổi base endpoint đổi được mọi signal | Signal-specific override có thể còn hiệu lực |
| Thành công ở receiver nghĩa backend đã index đủ | Còn forwarding, mapping, partial success và retention |
| Đổi gRPC sang HTTP chỉ cần đổi cổng | Cần đổi protocol/encoding/path phù hợp |

Bài thực hành: chọn một service thử và viết hợp đồng cho hai đường, chẳng hạn app → Agent → Datadog và app → Collector → Datadog. Chỉ triển khai đường phù hợp môi trường, dùng dữ liệu giả để kiểm chứng một signal trước. Sau đó giải thích nơi đặt credentials, base URL khác signal URL thế nào, và cách phân loại một lỗi mạng, một lỗi protocol cùng một lỗi xác thực.

Hoàn thành bài khi có thể chỉ rõ receiver của từng chặng, cấu hình nào quyết định endpoint/protocol, ai sở hữu credentials và bằng chứng nào xác nhận dữ liệu đã đi qua toàn bộ đường gửi.