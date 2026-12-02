# Gán service, source, status, host và tags cho log

Một log có nội dung đầy đủ vẫn khó điều tra nếu bị gán sai dịch vụ, công nghệ nguồn hoặc host. Ngược lại, gắn nhiều nhãn nhưng không phân biệt vai trò của chúng có thể tạo bộ lọc khó hiểu và làm mất liên kết giữa logs, metrics và traces.

Bài này hướng dẫn thiết kế ngữ cảnh cho log, cấu hình service/source/tags tại nơi thu thập, chuẩn hóa status và kiểm tra host. Ví dụ dùng dịch vụ `checkout-api` trong môi trường lab; hãy thay đường dẫn và tên theo hệ thống thực tế.

## 1. Năm loại thông tin cần phân biệt

| Trường | Câu hỏi nó trả lời | Giá trị ví dụ |
|---|---|---|
| `service` | Ứng dụng hoặc dịch vụ nào tạo sự kiện? | `checkout-api` |
| `source` | Log đến từ công nghệ hoặc integration nào? | `nginx`, `postgresql`, `checkout` |
| `status` | Mức độ nghiêm trọng của log là gì? | `info`, `warning`, `error` |
| `host` | Host gốc nào gắn với sự kiện? | Hostname mà Agent và hạ tầng nhận diện |
| Tags | Log thuộc môi trường, phiên bản, đội hoặc vùng nào? | `env:lab`, `team:commerce` |

Datadog dành cơ chế riêng cho các reserved attributes như service, source, status và host. Chúng không chỉ là các chuỗi bất kỳ nằm trong message. Các trường này tham gia trải nghiệm tìm kiếm, liên kết tín hiệu và xử lý log. [Attributes and Aliasing](https://docs.datadoghq.com/logs/log_configuration/attributes_naming_convention/).

Một cách phân loại hữu ích:

- **Danh tính dịch vụ:** service, env và version.
- **Ngữ cảnh thu thập:** source, host và metadata container.
- **Nội dung sự kiện:** message, status, mã lỗi, đường dẫn thao tác.
- **Chiều phân tích chung:** team, region, component và các tag được quản trị.

Không buộc mọi loại thông tin vào cùng một trường. Ví dụ `checkout-api-prod-v2-host17` là một tên service khó dùng để so sánh phiên bản hoặc môi trường.

## 2. Service là danh tính ứng dụng, source là công nghệ nguồn

Một service có thể có nhiều loại log. Chẳng hạn:

| Log | service | source |
|---|---|---|
| Log ứng dụng checkout | `checkout-api` | `checkout` hoặc nguồn phù hợp với formatter/integration |
| Access log NGINX phục vụ checkout | `checkout-edge` theo mô hình dịch vụ của đội | `nginx` |
| Log PostgreSQL | Tên dịch vụ database đã thống nhất | `postgresql` |

Service không nhất thiết phải trùng source. Source giúp lựa chọn pipeline tích hợp và parser phù hợp; khi dùng một integration có sẵn, chọn đúng tên source của integration đó.

Không gán `source:nginx` cho JSON nghiệp vụ tùy ý chỉ để nhận một pipeline có sẵn. Pipeline có thể không hiểu format, hoặc xử lý các thuộc tính theo giả định không đúng với ứng dụng.

Với nguồn tùy chỉnh, chọn một tên ổn định như `checkout` và thiết kế pipeline tương ứng nếu cần. JSON vẫn có thể được parse tự động; tên source tùy chỉnh không tự tạo parser nghiệp vụ đặc thù.

Service cần thống nhất với APM khi cùng một ứng dụng. `checkout-api` trong traces nhưng `checkout_api_prod` trong logs sẽ gây khó khăn cho việc đi từ triệu chứng tới log liên quan. Dùng tag env để phân biệt production thay vì thêm môi trường vào service một cách không nhất quán.

## 3. Chọn nơi chịu trách nhiệm gán từng trường

Một log có thể nhận ngữ cảnh từ nhiều tầng. Ghi rõ tầng nào chịu trách nhiệm chính giúp giảm xung đột.

| Thông tin | Nơi thường cung cấp | Điều cần kiểm tra |
|---|---|---|
| service | Cấu hình thu thập, Unified Service Tagging hoặc nội dung được remap | Giá trị cuối cùng có khớp dịch vụ thật không |
| source | Cấu hình log hoặc metadata tương ứng | Có khớp công nghệ và pipeline cần chạy không |
| status | Trường severity trong log, parsing và Status Remapper | Trường chính thức có đúng với mức nguồn không |
| host | Agent, forwarder hoặc JSON preprocessing theo thiết kế | Có gán nhầm host trung gian hay host của hệ thống khác không |
| env/version | Cấu hình triển khai hoặc tag theo workload | Có một giá trị nhất quán cho sự kiện không |
| team/region/component | Cấu hình nguồn hoặc metadata được trích xuất | Có đúng phạm vi và không xung đột với tag kế thừa không |

Agent, preprocessing và pipeline không tạo thành một quy tắc đơn giản “giá trị viết sau cùng luôn thắng”. Từng loại trường và processor có hành vi riêng.

Hãy thiết kế một nguồn có trách nhiệm cho mỗi danh tính, rồi kiểm tra giá trị chính thức sau xử lý. Khi phải duy trì nhiều nguồn khai báo, chúng cần thống nhất bằng cấu hình triển khai thay vì dựa vào thứ tự tình cờ.

## 4. Ví dụ thu thập file trên host

Giả sử ứng dụng ghi JSON một dòng vào `/var/log/checkout/app.log`, Agent đã kết nối đúng Datadog site và tài khoản dịch vụ đọc được file.

Trong cấu hình chính của Agent, bật thu thập log nếu chưa bật:

```yaml
logs_enabled: true
```

Trong cấu hình nguồn log, chẳng hạn thư mục `conf.d/checkout.d/`, dùng một file `conf.yaml` với nội dung:

```yaml
logs:
  - type: file
    path: /var/log/checkout/app.log
    service: checkout-api
    source: checkout
    tags:
      - env:lab
      - version:1.4.0
      - team:commerce
      - component:api
```

Sau thay đổi, áp dụng cấu hình theo phương thức quản lý Agent của môi trường và xem `datadog-agent status` để xác nhận nguồn log đang được theo dõi. Một dòng log phải kết thúc bằng newline để Agent có thể gửi. [Host Agent Log Collection](https://docs.datadoghq.com/agent/logs/).

Ví dụ gán env ở nguồn log để phạm vi rõ ràng. Nếu một host chạy cả lab và production, đặt `env:lab` toàn cục cho host có thể gắn nhầm ngữ cảnh cho dữ liệu khác.

Không thêm `status: error` vào toàn bộ cấu hình nguồn chỉ vì muốn bắt log lỗi. Một file có thể chứa info, warning và error; severity nên được xác định cho từng sự kiện.

Cũng không dùng một tag thường `host:...` để tự sửa danh tính host chính thức. Kiểm tra cơ chế host mà Agent hoặc preprocessing đang sử dụng.

## 5. Thiết kế JSON log để ngữ cảnh không bị mơ hồ

Một sự kiện lỗi thử nghiệm có thể có dạng:

```json
{"message":"Payment provider timed out","status":"error","event":"payment_timeout","lab_run":"log-context-01","http":{"method":"POST","route":"/checkout","status_code":504},"upstream":{"host":"payments.internal"}}
```

Một sự kiện bình thường:

```json
{"message":"Checkout request accepted","status":"info","event":"checkout_accepted","lab_run":"log-context-01","http":{"method":"POST","route":"/checkout","status_code":202}}
```

Ví dụ không khai báo service hoặc host trong JSON vì hai thông tin đó đã có nguồn chịu trách nhiệm ở cấu hình thu thập. Việc bỏ khai báo ở đây giúp giảm xung đột; nếu ứng dụng là nơi quản lý chúng, hãy dùng một hợp đồng rõ ràng thay thế.

`upstream.host` biểu diễn máy đích của lời gọi tới payment provider. Nó khác host gốc tạo ra log. Phân biệt này quan trọng khi điều tra lỗi mạng: máy bị gọi không nên bị gán thành máy đang chạy checkout.

Thuộc tính `lab_run` dùng để tìm đúng lô thử nghiệm. Nó là một thuộc tính của sự kiện, không cần được biến thành tag toàn cục.

Không thêm timestamp lịch sử cố định rồi quên đổi khi chạy thử. Nếu nguồn có timestamp, bảo đảm định dạng, múi giờ và ánh xạ ngày đúng; lỗi thời gian có thể khiến bạn tìm sai khoảng dù các trường ngữ cảnh đều hợp lệ.

## 6. JSON preprocessing và pipeline có vai trò khác nhau

JSON logs được Datadog parse tự động. Trước pipeline, preprocessing xử lý các reserved attributes theo cấu hình, trong đó có service, status, host, timestamp và message.

Sau đó, các pipeline phù hợp áp dụng processor để trích xuất, chuẩn hóa hoặc remap. Việc một thuộc tính đã được parse không bảo đảm nó đã trở thành trường chính thức mà giao diện và truy vấn reserved attribute sử dụng. [Log Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Ví dụ ứng dụng cũ phát:

```json
{"message":"Checkout queue is growing","app_name":"checkout-api","severity_text":"WARN","lab_run":"log-context-02"}
```

Hai thuộc tính `app_name` và `severity_text` có thể được tìm như thuộc tính tùy chỉnh. Nếu muốn dùng chúng làm service và status chính thức, cần ánh xạ phù hợp:

| Thuộc tính nguồn | Giá trị | Trường đích mong muốn |
|---|---|---|
| `app_name` | `checkout-api` | official service |
| `severity_text` | `WARN` | official status `warning` |

Với nguồn có định dạng riêng, lựa chọn giữa sửa formatter ứng dụng và thêm ánh xạ ở pipeline phụ thuộc quyền sở hữu. Việc sửa tại ứng dụng giúp những đích khác cũng nhận một schema ổn định; pipeline hữu ích khi cần hỗ trợ các nguồn chưa thể thay đổi.

Thay đổi pipeline ở intake chủ yếu tác động log mới đi qua xử lý. Tìm lại một log cũ không phải cách xác nhận rằng ánh xạ mới đã được áp dụng. Phát một lô mới có `lab_run` khác để kiểm chứng.

## 7. Status là severity, không phải HTTP status code

Các giá trị thường gặp của official status gồm debug, info, notice, warning, error, critical, alert và emerg; một số luồng có trạng thái OK theo ánh xạ tương ứng.

`status:error` trong Log Explorer là mức nghiêm trọng. `http.status_code:500` mô tả kết quả HTTP. Không đặt số 500 trực tiếp vào trường severity rồi mong mọi bộ xử lý hiểu đó là error.

Log Status Remapper dùng quy tắc severity riêng, gồm ánh xạ số Syslog từ 0 đến 7 và một số chuỗi. `WARN` có thể thành warning, `ERROR` thành error. Giá trị tùy ý không nằm trong hợp đồng có thể bị diễn giải không như mong muốn. [Log Status Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_status_remapper/).

Với trường `severity_text`, một processor minh họa:

```json
{
  "type": "status-remapper",
  "name": "Use application severity",
  "is_enabled": true,
  "sources": ["severity_text"]
}
```

Đây là payload mô tả processor, không phải cấu hình để dán vào `logs:` của Agent.

Nếu cần suy severity từ mã HTTP, hãy thiết kế mapping rõ, chẳng hạn tạo category theo nhóm mã rồi dùng Status Remapper. Quy tắc đó phải phản ánh mục tiêu của loại log; một lỗi HTTP dự kiến của người dùng và một exception hệ thống có thể cần xử lý khác nhau. [Remap Custom Severity Values](https://docs.datadoghq.com/logs/guide/remap-custom-severity-to-official-log-status/).

Một dòng message chứa chữ ERROR nhưng official status vẫn info thường là dấu hiệu cần kiểm tra parsing và remapping. Tìm text không thay thế việc chuẩn hóa severity. [Logs Show Info Status for Warnings or Errors](https://docs.datadoghq.com/logs/guide/logs-show-info-status-for-warnings-or-errors/).

## 8. Service Remapper và thứ tự xử lý

Nếu service nằm trong `app_name`, Service Remapper có thể sử dụng thuộc tính đó làm official service:

```json
{
  "type": "service-remapper",
  "name": "Use application service name",
  "is_enabled": true,
  "sources": ["app_name"]
}
```

Trước khi thêm processor, bảo đảm thuộc tính tồn tại tại bước đó. Với log text, cần parse ra thuộc tính trước; với JSON, xác nhận đúng đường dẫn và kiểu giá trị.

Service Remapper không tuân theo giả định “processor cuối luôn thắng”. Tài liệu của processor nêu chỉ remapper đầu tiên phù hợp được xét theo thứ tự áp dụng. [Service Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/service_remapper/).

Tương tự, Status Remapper có quy tắc về processor đầu tiên được áp dụng. Một pipeline riêng của đội có thể không sửa được kết quả nếu một remapper trước đó đã xử lý cùng log.

Cách điều tra là dùng một log mẫu và theo dõi:

1. Log có khớp filter pipeline không?
2. Thuộc tính nguồn đã được parse chưa?
3. Có processor nào trước đó gán service hoặc status không?
4. Giá trị chính thức sau xử lý là gì?
5. Một lô log mới có dùng đúng cấu hình hiện hành không?

Giữ filter pipeline đủ hẹp để tránh remap service của các ứng dụng không liên quan.

## 9. Host cần phản ánh nguồn gốc đúng

Agent thường tự đặt host của log và Datadog có thể gắn các host tags tương ứng. Gán sai host có thể làm mất ngữ cảnh hạ tầng hoặc nối log với nhầm máy.

Một trường hợp nguy hiểm:

```json
{"message":"Upstream connection failed","host":"payments.internal","status":"error"}
```

Nếu `host` ở đây thực chất là máy đích của request, JSON preprocessing có thể hiểu nhầm thành host gốc của log. Các khóa JSON như `host`, `hostname` hoặc `syslog.hostname` có thể ghi đè hostname mà Agent xác định theo cấu hình preprocessing. [Container Log Collection Troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/log-collection/).

Đổi schema cho rõ:

```json
{"message":"Upstream connection failed","upstream":{"host":"payments.internal"},"status":"error"}
```

Không dùng Service Remapper hoặc một tag tùy ý làm giải pháp thay cho host preprocessing. Với JSON, việc dùng một thuộc tính làm official host cần được kiểm tra trong cấu hình preprocessing tương ứng.

Trong Kubernetes, tên container, pod và node là những danh tính khác nhau. Log thường có official host do Agent gắn cùng các tag metadata pod/container; không cần ép mọi tên container thành host.

Với một collector trung gian, phải biết log có mang danh tính máy phát ban đầu hay chỉ mang danh tính máy thu hộ. Thiết kế này cần nhất quán với cách host metrics được nhận diện nếu muốn liên kết chính xác.

## 10. Tags cho môi trường và phân tích chung

Một bộ tag nhỏ nhưng rõ thường hữu ích hơn nhiều nhãn được thêm tùy ý:

| Tag | Vai trò | Ví dụ |
|---|---|---|
| env | Phân biệt môi trường | `lab`, `staging`, `prod` |
| version | Phiên bản ứng dụng | `1.4.0`, commit hoặc release ID đã thống nhất |
| team | Đội chịu trách nhiệm | `commerce` |
| region | Vùng triển khai | `ap-southeast-1` |
| component | Vai trò thành phần | `api`, `worker` |

Unified Service Tagging dùng env, service và version để kết nối logs, metrics và traces. Version ứng dụng cần phân biệt với mọi thông tin phiên bản khác như Agent hoặc runtime. Xem giá trị thực tế và nguồn tạo tag thay vì suy ra từ tên khóa. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Không đưa order ID, request ID hoặc một message tự do thành tag chung của nguồn log. Các giá trị riêng từng sự kiện phù hợp hơn với thuộc tính JSON được quản trị. Không cần tạo facet chỉ để tìm một thuộc tính trong quá trình điều tra cơ bản.

Tag và thuộc tính có thể cùng tồn tại nhưng có cú pháp tìm khác nhau. Ví dụ `env:lab` tìm tag env, còn `@lab_run:log-context-01` tìm thuộc tính lab_run.

Nếu một log có hai env do tag toàn cục và tag workload xung đột, bộ lọc production có thể chọn một sự kiện vốn không nên thuộc production. Sửa quyền sở hữu giá trị tại cấu hình triển khai thay vì hy vọng một giá trị tự ghi đè giá trị kia.

## 11. Ví dụ container và Kubernetes

Với Docker, cấu hình log có thể được cung cấp bằng label của container ứng dụng. Ví dụ một phần khai báo Compose:

```yaml
services:
  checkout-api:
    image: registry.example.com/checkout-api:1.4.0
    labels:
      com.datadoghq.tags.env: "lab"
      com.datadoghq.tags.service: "checkout-api"
      com.datadoghq.tags.version: "1.4.0"
      com.datadoghq.ad.logs: '[{"source":"checkout","service":"checkout-api"}]'
```

Đây là phần metadata ứng dụng, không phải một bản cài đặt Agent hoàn chỉnh. Agent vẫn cần bật log collection, có khả năng khám phá container và đọc stdout/stderr hoặc file theo mô hình đã chọn. [Docker Log Collection](https://docs.datadoghq.com/containers/docker/log/).

Với Kubernetes, đặt nhãn và annotation trong Pod template của workload. Ví dụ phần metadata:

```yaml
spec:
  template:
    metadata:
      labels:
        tags.datadoghq.com/env: "lab"
        tags.datadoghq.com/service: "checkout-api"
        tags.datadoghq.com/version: "1.4.0"
      annotations:
        ad.datadoghq.com/checkout-api.logs: >-
          [{"source":"checkout","service":"checkout-api"}]
```

`checkout-api` trong khóa annotation phải khớp tên container mục tiêu. Với cấu hình Unified Service Tagging đầy đủ, áp dụng các nhãn tương ứng lên workload cha và Pod template theo tài liệu triển khai.

Nếu bật collect-all mà không đặt danh tính tường minh, service/source có thể lấy theo short image name. Điều đó thuận tiện để bắt đầu nhưng có thể không khớp service trong APM. Xác minh giá trị cuối cùng sau triển khai. [Kubernetes Log Collection](https://docs.datadoghq.com/containers/kubernetes/log/).

Không sao chép nhãn vào metadata của Agent rồi mong chúng đại diện riêng cho từng ứng dụng. Metadata cần ở đúng workload hoặc đúng cấu hình nguồn được Agent sử dụng.

## 12. Xác minh bằng tìm kiếm và một log mới

Sau khi phát hai sự kiện mẫu, tìm lô thử theo thuộc tính riêng trước:

```text
@lab_run:log-context-01
```

Sau đó thêm điều kiện theo từng bước:

```text
service:checkout-api env:lab @lab_run:log-context-01
```

```text
service:checkout-api source:checkout status:error @lab_run:log-context-01
```

Với HTTP code:

```text
service:checkout-api @http.status_code:504 @lab_run:log-context-01
```

Reserved attributes như service, source, status và host không cần tiền tố `@`; các thuộc tính tùy chỉnh dùng cú pháp attribute search. Không cần tạo facet cho mọi thuộc tính mới có thể tìm cơ bản. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Mở chi tiết log và xác nhận:

| Điều cần chứng minh | Bằng chứng |
|---|---|
| Đúng service | Official service là checkout-api |
| Đúng source | Source khớp cấu hình và format |
| Đúng status | Sự kiện timeout có severity error |
| Đúng host | Host gốc khớp máy/node kỳ vọng |
| Đúng tags | env, version và team có giá trị đúng, không xung đột |
| Không lẫn máy đích | upstream.host là thuộc tính riêng, không trở thành official host |
| Có thể liên kết tín hiệu | env/service/version thống nhất với telemetry liên quan |

Nếu đã có APM, kiểm tra thêm trace/span ID được ứng dụng inject đúng và dữ liệu trace còn có thể truy cập. Chỉ có chung service chưa đủ tạo liên kết tới một trace cụ thể.

## 13. Khoanh vùng khi trường cuối cùng sai

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| Log nằm ở service theo tên image | Thiếu UST hoặc Autodiscovery log config tường minh |
| JSON có app_name nhưng service không đổi | Thuộc tính tùy chỉnh chưa được remap |
| Message ghi ERROR nhưng status là info | Chưa parse/remap severity hoặc remapper trước đó đã áp dụng |
| HTTP 500 không thành error | HTTP code chưa được ánh xạ sang severity theo thiết kế |
| Log gắn vào host máy đích | JSON host/hostname bị preprocessing dùng làm host chính thức |
| Thiếu host tags kỳ vọng | Official host không khớp host thật hoặc metadata không có |
| Có hai env/version không mong muốn | Tag toàn cục, nguồn log và workload khai báo xung đột |
| Thay pipeline mà log cũ không đổi | Đang kiểm tra dữ liệu đã được xử lý trước khi thay đổi |
| File có log nhưng Agent chưa gửi | Quyền đọc, cấu hình nguồn, newline và trạng thái tail |
| Tìm reserved field không ra nhưng thấy JSON tương tự | Trường mới là thuộc tính tùy chỉnh hoặc đang xem sai scope/thời gian |

Agent gửi source, service và host tách khỏi danh sách tag thông thường. Một thao tác lọc tag cùng tên không nhất thiết xóa các reserved value tương ứng. Đọc đúng loại cấu hình cần thay đổi. [Log Agent Tags](https://docs.datadoghq.com/agent/logs/agent_tags/).

Khi sửa, phát một lô mới với định danh lab_run mới, giữ một mẫu trước và một mẫu sau để so sánh. Không thay nhiều lớp cùng lúc nếu mục tiêu là biết chính xác lớp nào gây xung đột.

## 14. Bài thực hành và tiêu chí hoàn thành

Trong lab, cấu hình một nguồn file hoặc container, phát một log info và một log error với cùng lab_run. Đầu tiên chỉ dùng service/source/tags từ cấu hình thu thập và status từ JSON.

Tiếp theo, thử một nguồn có `severity_text` và `app_name`. Dùng pipeline preview hoặc cấu hình lab để chuẩn hóa chúng, rồi phát log mới để xác nhận trường chính thức.

Cuối cùng, mô phỏng một trường JSON chứa máy đích. So sánh schema `host` ở cấp gốc với `upstream.host` và giải thích tác động mà không thay hostname toàn hệ thống sản phẩm.

Bài hoàn thành khi:

- Có thể tìm lô thử bằng thuộc tính riêng.
- Official service, source, status và host đúng ý nghĩa.
- Tag env/version không bị gán lẫn giữa workload.
- Hiểu tầng nào cung cấp mỗi trường.
- Có bằng chứng mẫu mới sau khi thay cấu hình.
- Có thể nối ngữ cảnh log với metric hoặc trace bằng danh tính thống nhất.

Câu hỏi tự kiểm tra:

- Vì sao service không cần trùng source?
- Source sai có thể làm pipeline nào bị chọn nhầm?
- Vì sao status 500 không tự tương đương severity error?
- Thuộc tính app_name đã parse có chắc trở thành official service không?
- Vì sao chỉ thêm tag host không phải cách sửa host preprocessing?
- Một trường host của máy upstream có thể làm mất host tags đúng như thế nào?
- Env nên đặt toàn cục khi nào, theo workload khi nào?
- Làm thế nào chứng minh một thay đổi pipeline đã có tác dụng trên log mới?

Ngữ cảnh log có thể tin cậy khi mỗi trường có ý nghĩa rõ, có nguồn chịu trách nhiệm và được xác minh trên sự kiện thực tế sau xử lý.