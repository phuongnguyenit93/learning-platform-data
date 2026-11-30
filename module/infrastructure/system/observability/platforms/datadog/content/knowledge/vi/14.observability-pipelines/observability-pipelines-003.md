# Kết nối source, processor và destination được hỗ trợ

Một Observability Pipeline có thể nhìn rất đơn giản trên canvas: nguồn dữ liệu, một vài bước xử lý và nơi nhận. Tuy nhiên, nối được các khối chưa đủ để chứng minh dữ liệu đi đúng đường và giữ đúng ý nghĩa.

Bài này hướng dẫn chọn thành phần được hỗ trợ, kiểm tra hợp đồng dữ liệu giữa các thành phần và xác nhận một luồng log hoạt động từ đầu tới cuối. Ví dụ chính dùng **Datadog Agent → Edit Fields → Datadog Logs** trong môi trường lab.

Observability Pipelines Worker chạy trong hạ tầng của tổ chức để thu nhận, xử lý và định tuyến dữ liệu. Giao diện Datadog dùng để cấu hình và quản lý pipeline; dữ liệu đi qua Worker theo triển khai đã chọn. [Tài liệu Observability Pipelines](https://docs.datadoghq.com/observability_pipelines/)

Các hostname, tên pipeline và sự kiện dưới đây là minh họa. Bài không cài Worker, đổi Agent hoặc gửi dữ liệu thật.

## 1. Hiểu hợp đồng giữa ba loại thành phần

| Thành phần | Vai trò | Những điều phải xác định |
|---|---|---|
| Source | Nhận dữ liệu vào Worker | Loại tín hiệu, giao thức, địa chỉ, xác thực, định dạng |
| Processor | Biến đổi hoặc quyết định xử lý sự kiện | Trường đầu vào, filter, thứ tự, kiểu dữ liệu và đầu ra |
| Destination | Gửi dữ liệu ra khỏi Worker | Hệ thống đích, schema, endpoint, quyền ghi, cách kiểm chứng |

Ví dụ:

```mermaid
flowchart LR
    A["Ứng dụng lab"] --> B["Datadog Agent"]
    B --> C["Worker: Datadog Agent source"]
    C --> D["Edit Fields: thêm pipeline_lab"]
    D --> E["Datadog Logs destination"]
    E --> F["Datadog Log Management"]
```

Một cạnh trong sơ đồ biểu diễn ý định truyền dữ liệu. Để cạnh đó hoạt động, cần cả cấu hình hợp lệ lẫn đường mạng, thông tin xác thực và dữ liệu tương thích.

Ba trạng thái khác nhau cần phân biệt:

```text
Đã dựng cấu hình
Đã triển khai cấu hình tới Worker
Đã quan sát dữ liệu phù hợp ở đích
```

Không gộp chúng thành một câu “pipeline đã chạy” khi mới hoàn thành bước đầu.

## 2. Chọn thành phần theo danh mục hiện tại

Danh mục source có các lựa chọn như Datadog Agent, Kafka, Fluentd/Fluent Bit, HTTP và OpenTelemetry. Danh mục destination có các đích như Datadog Logs, Kafka, các hệ thống lưu trữ cloud và công cụ phân tích khác. Cần chọn đúng loại tín hiệu và tài liệu của từng connector. [Danh mục Sources](https://docs.datadoghq.com/observability_pipelines/sources/), [Danh mục Destinations](https://docs.datadoghq.com/observability_pipelines/destinations/)

Đánh giá một kết nối qua các câu hỏi:

| Khía cạnh | Câu hỏi kiểm tra |
|---|---|
| Loại tín hiệu | Thành phần này hỗ trợ logs, metrics hay một loại dữ liệu khác? |
| Phiên bản | Worker đang chạy có hỗ trợ lựa chọn hoặc tùy chọn cần dùng không? |
| Giao thức | Bên gửi dùng đúng giao thức source nhận không? |
| Định dạng | Payload có đúng cấu trúc mà source giải mã được không? |
| Xác thực | Worker và hệ thống đích có dùng đúng cơ chế được connector hỗ trợ không? |
| Quyền | Có quyền nhận, đọc hoặc ghi đúng tài nguyên không? |
| Ngữ nghĩa | Một event đầu vào sẽ trở thành gì sau xử lý? |
| Kiểm chứng | Có cách nhận diện event đó ở đầu ra không? |

Không suy ra khả năng tương thích chỉ vì hai sản phẩm đều có HTTP hoặc đều có chữ JSON.

Ví dụ, một endpoint nhận giao thức riêng của Agent không phải endpoint nhận tùy ý mọi JSON do một HTTP client gửi tới. Nếu dùng một nguồn tổng quát, phải cấu hình theo hợp đồng của chính nguồn đó.

### Chú ý cách thu thập thực tế

Nếu dữ liệu được thu qua OpenTelemetry Collector đi kèm Datadog Agent, tài liệu hướng dẫn dùng OpenTelemetry source cho đường đó. Không chọn Datadog Agent source chỉ vì trên máy cũng có Datadog Agent. [Tài liệu Datadog Agent Source](https://docs.datadoghq.com/observability_pipelines/sources/datadog_agent/)

Trong bài, giả định đang dùng đường thu thập log thông thường của Agent và source tương ứng được Worker hiện tại hỗ trợ.

## 3. Lập kế hoạch cho một luồng tối thiểu

Mục tiêu lab:

> Một log từ Agent đi qua Worker, được thêm thuộc tính nhận diện bằng processor, rồi xuất hiện trong Datadog Logs với message ban đầu còn đọc được.

Cấu hình mục tiêu:

| Hạng mục | Giá trị minh họa |
|---|---|
| Pipeline | `lab-agent-to-datadog` |
| Source | Datadog Agent cho logs |
| Địa chỉ Worker phía Agent truy cập | `opw.lab.internal:8282` |
| Processor | Edit Fields, thao tác Add field |
| Filter processor | `*` trong luồng lab tối thiểu |
| Thuộc tính thêm | `pipeline_lab` |
| Giá trị | `connect-v1` |
| Destination | Datadog Logs |
| Message nhận diện | `OPWLABCONNECT42` |

Bắt đầu với một processor không làm mất dữ liệu giúp kiểm tra kết nối trước khi thêm parse, filter hoặc sampling.

Không nên cùng lúc:

- Đổi nguồn thu thập.
- Thêm nhiều bước đổi schema.
- Loại một phần dữ liệu.
- Gửi ra nhiều đích.
- Đổi toàn bộ tag và trường dành riêng.

Khi có nhiều biến thay đổi, rất khó biết sự kiện biến mất vì kết nối, điều kiện filter hay biến đổi dữ liệu.

### Ghi trạng thái trước khi chuyển tuyến

Trước khi hướng Agent qua Worker, ghi:

```text
Agent đang gửi đi đâu?
Luồng lab có những loại log nào?
Đích Datadog thuộc tổ chức/site nào?
Worker nào sẽ nhận cấu hình?
Phiên bản Worker và phiên bản cấu hình là gì?
Có đường gửi trực tiếp nào vẫn chạy song song không?
```

Điều này giúp nhận ra dữ liệu trùng khi cùng một sự kiện đi hai đường.

## 4. Phân biệt địa chỉ lắng nghe và địa chỉ kết nối

Hai địa chỉ thường bị nhầm:

| Loại | Ví dụ | Ai dùng |
|---|---|---|
| Bind address | `0.0.0.0:8282` | Worker dùng để mở listener trong môi trường của nó |
| URL kết nối | `http://opw.lab.internal:8282` | Agent dùng để tìm tới Worker |

`0.0.0.0` trong bind address không phải hostname để mọi Agent đưa vào URL gửi dữ liệu.

Nếu Worker chạy trong container hoặc Kubernetes, cần xét thêm:

```text
Cổng trong Worker
Cổng được publish hoặc service port
DNS mà Agent phân giải được
Đường mạng từ Agent tới listener
Load balancer, nếu có
Giao thức HTTP hoặc HTTPS phù hợp cấu hình TLS
```

Một Worker có listener nội bộ hoạt động nhưng chưa được service hoặc firewall cho phép truy cập vẫn chưa nhận được log từ Agent khác máy.

### Endpoint phía source khác endpoint phía destination

Trong ví dụ:

```text
Agent → Worker:
opw.lab.internal:8282

Worker → Datadog:
endpoint intake của Datadog site và cấu hình tương ứng
```

Không đặt URL intake Datadog vào ô bind address của source. Cũng không đặt địa chỉ Worker làm đích Datadog Logs rồi kỳ vọng dữ liệu tự chuyển sang cloud.

Ví dụ URL HTTP trong bài dành cho đường lab đã được tổ chức xác định. Khi triển khai có TLS, dùng scheme, chứng chỉ và hostname khớp cấu hình; kiểm tra theo tài liệu connector thay vì chỉ đổi chữ http thành https.

## 5. Tạo source Datadog Agent trên Worker

Source Datadog Agent nhận log từ Agent. Với biến môi trường mặc định, `DD_OP_SOURCE_DATADOG_AGENT_ADDRESS` xác định socket mà Worker lắng nghe. [Tài liệu Datadog Agent Source](https://docs.datadoghq.com/observability_pipelines/sources/datadog_agent/#secret-defaults)

Mô tả cấu hình lab:

```text
Source type: Datadog Agent
Signal: Logs
Address identifier: SOURCE_DATADOG_AGENT_ADDRESS
Giá trị lúc Worker chạy: 0.0.0.0:8282
```

Khi dùng cơ chế secret identifiers trong giao diện, nhập tên định danh theo hướng dẫn, không nhập nhầm giá trị vào ô dành cho định danh. Giá trị thật được cung cấp cho Worker bằng phương thức triển khai đã chọn.

Sau khi cài hoặc cập nhật Worker, kiểm tra:

1. Worker khởi động được.
2. Listener mở ở địa chỉ và cổng dự kiến.
3. DNS và mạng từ Agent tới listener hoạt động.
4. Worker đã nhận đúng pipeline.
5. Không có lỗi bind cổng hoặc lỗi cấu hình source.

Một cổng đang mở mới chứng minh một phần kết nối mạng. Cần gửi log đúng giao thức và xem source thực sự nhận event.

## 6. Hướng Agent gửi log qua Worker

Đoạn cấu hình Agent minh họa theo tài liệu:

```yaml
observability_pipelines_worker:
  logs:
    enabled: true
    url: "http://opw.lab.internal:8282"
```

Sau khi cập nhật cấu hình Agent, áp dụng bằng quy trình restart hoặc triển khai phù hợp môi trường. [Tài liệu kết nối Agent tới Worker](https://docs.datadoghq.com/observability_pipelines/sources/datadog_agent/#connect-the-datadog-agent-to-the-observability-pipelines-worker)

Đây là trích đoạn cho đường logs, không phải một file cấu hình Agent đầy đủ. Giữ các phần khác theo cấu hình thực tế của lab.

Kiểm tra ở phía Agent:

- Đã thu được dòng log thử từ nguồn ứng dụng chưa?
- Cấu hình mới có thực sự được nạp không?
- URL trỏ tới Worker, không phải hostname cũ?
- Nếu có load balancer, cổng và giao thức có khớp không?
- Có lỗi kết nối, TLS hoặc xác thực không?

### Tránh tự thu lại telemetry của Worker

Với Agent trong container, tài liệu yêu cầu loại log Observability Pipelines khỏi đường thu thập tương ứng để tránh trùng, vì Worker tự gửi telemetry của nó tới Datadog. Sử dụng cấu hình exclude phù hợp với Docker hoặc Helm theo hướng dẫn. [Tài liệu Datadog Agent Source](https://docs.datadoghq.com/observability_pipelines/sources/datadog_agent/)

Khi kiểm chứng, dùng một message lab riêng biệt để không nhầm log ứng dụng với log nội bộ của Worker.

## 7. Thêm processor và xác định đầu ra mong muốn

Edit Fields hỗ trợ thêm, xóa và đổi tên trường. Thao tác Add field lưu giá trị dưới dạng chuỗi; nếu trường đã tồn tại, Worker ghi lỗi và giữ giá trị cũ. [Tài liệu Edit Fields Processor](https://docs.datadoghq.com/observability_pipelines/processors/edit_fields/)

Cấu hình cho bài tập:

```text
Processor: Edit Fields
Operation: Add field
Filter: *
Field: pipeline_lab
Value: connect-v1
```

Ví dụ một phần event tại Worker trước xử lý:

```json
{
  "message": "OPWLABCONNECT42 seq=1 kind=info",
  "service": "opw-lab",
  "ddsource": "lab",
  "ddtags": ["env:lab"]
}
```

Đây là mô hình event để đọc hiểu, không phải payload giao thức dùng để tự gửi trực tiếp vào source.

Đầu ra mong muốn sau processor:

```json
{
  "message": "OPWLABCONNECT42 seq=1 kind=info",
  "service": "opw-lab",
  "ddsource": "lab",
  "ddtags": ["env:lab"],
  "pipeline_lab": "connect-v1"
}
```

Thuộc tính mới là dấu hiệu cho biết event đã đi qua bước xử lý mong muốn. Chỉ tìm được message mà không có thuộc tính chưa đủ chứng minh nó đã đi đúng nhánh; message có thể đến từ đường gửi khác.

### Filter của processor thường không phải lệnh loại log

Với phần lớn processor, filter xác định event nào được biến đổi; event không khớp tiếp tục đi tới bước sau mà không bị xử lý bởi processor đó.

Filter Processor là trường hợp riêng: chỉ event khớp query được gửi tiếp, event không khớp bị loại. [Tài liệu Filter Processor](https://docs.datadoghq.com/observability_pipelines/processors/filter/)

Ví dụ:

| Cấu hình | Event không khớp |
|---|---|
| Add field chỉ áp dụng cho service A | Tiếp tục, không có trường được thêm bởi bước đó |
| Filter Processor chỉ giữ service A | Không đi tiếp trong đường xử lý đó |

Nhầm hai cơ chế này có thể làm một nhánh tiếp tục gửi dữ liệu chưa được xử lý như mong muốn.

## 8. Đọc schema và query theo đúng vị trí trong pipeline

Event trong Worker chưa chắc có cấu trúc giống khi nhìn ở Log Explorer.

Đặc biệt, nguồn Datadog Agent dùng các trường `ddsource` và `ddtags`; không tự thay chúng bằng `source` và `tags` trong filter của Worker. [Tài liệu Logs Search Syntax của Observability Pipelines](https://docs.datadoghq.com/observability_pipelines/search_syntax/logs/#ddsource-and-ddtags)

Ví dụ filter phía Worker:

```text
service:opw-lab
```

Nếu đang kiểm tra một thuộc tính mới được thêm:

```text
pipeline_lab:connect-v1
```

Query của Observability Pipelines dùng cú pháp thuộc tính được tài liệu của sản phẩm này mô tả. Cần đối chiếu phiên bản Worker, vì cú pháp filter đã có thay đổi giữa các phiên bản. [Tài liệu Logs Search Syntax](https://docs.datadoghq.com/observability_pipelines/search_syntax/logs/)

Ở phía Log Explorer, một thuộc tính tùy chỉnh thường được tìm theo cú pháp của Log Management, chẳng hạn:

```text
service:opw-lab @pipeline_lab:"connect-v1" OPWLABCONNECT42
```

Không coi hai ô query ở hai sản phẩm là một nơi duy nhất có thể sao chép mọi cú pháp qua lại.

### Khi thêm Parse JSON

Giả sử message ban đầu là chuỗi JSON:

```json
{
  "message": "{\"event_name\":\"checkout_completed\",\"duration_ms\":120}"
}
```

Parse JSON trên trường `message` chuyển nội dung đó thành object nằm tại chính trường `message`, không mặc nhiên làm phẳng mọi thuộc tính lên gốc. [Tài liệu Parse JSON Processor](https://docs.datadoghq.com/observability_pipelines/processors/parse_json/)

Đầu ra về mặt cấu trúc:

```json
{
  "message": {
    "event_name": "checkout_completed",
    "duration_ms": 120
  }
}
```

Một processor chạy sau phải tham chiếu đúng đường dẫn, ví dụ `message.event_name`, hoặc có bước chuyển trường được thiết kế rõ.

Nếu muốn message cuối cùng là chuỗi dễ đọc, cần thiết kế bước tiếp theo phù hợp. Không thêm parser rồi giả định mọi destination và pipeline phía sau đều chấp nhận cùng cách dùng trường message.

## 9. Thứ tự processor là một phần của hợp đồng

Các processor thực hiện theo thứ tự; bước sau nhận kết quả từ các bước trước. [Tài liệu Processors](https://docs.datadoghq.com/observability_pipelines/processors/)

Ví dụ:

```text
Chuỗi JSON trong message
    → Parse JSON
    → đọc message.event_name
    → đổi hoặc bổ sung trường cần dùng
    → gửi destination
```

Nếu lọc `message.event_name` trước khi parse, trường đó có thể chưa tồn tại. Nếu xóa một trường trước rồi mới dựa vào nó để chọn nhánh, quyết định ở bước sau cũng thay đổi.

Khi thêm mỗi processor, xác định:

| Câu hỏi | Ví dụ |
|---|---|
| Nó cần trường nào? | `message.event_name` |
| Trường đó đã tồn tại ở bước này chưa? | Chỉ có sau Parse JSON |
| Nó thay đổi kiểu dữ liệu nào? | Message từ chuỗi thành object |
| Nó có thể giảm số event không? | Filter, sampling hoặc reduce tùy cấu hình |
| Nó có thể làm tăng số event không? | Tùy processor và thiết kế |
| Đích có cần trường cũ không? | Cần message hoặc metadata để đọc và định tuyến |

Với luồng lab đầu tiên, chỉ dùng Add field để giảm số giả định phải kiểm tra. Sau khi xác nhận kết nối, thêm từng bước và cập nhật đầu ra mong muốn.

## 10. Chọn destination theo mục đích, không chỉ theo tên hệ thống

Datadog Logs destination gửi log đã xử lý vào Datadog Log Management. Cần đối chiếu tổ chức, site và cấu hình triển khai Worker để biết dữ liệu đang đi tới đâu. [Tài liệu Datadog Logs Destination](https://docs.datadoghq.com/observability_pipelines/destinations/datadog_logs/)

Trong lab, chọn một tổ chức và một đường gửi đã xác định. Chưa cần mở rộng sang nhiều tổ chức.

Một số lựa chọn có tên gần nhau nhưng khác mục tiêu:

| Mục tiêu | Connector cần xem |
|---|---|
| Đưa log vào Log Management | Datadog Logs |
| Gửi dữ liệu tới một hệ thống Kafka | Kafka destination |
| Ghi file theo định dạng thông thường lên S3 | Amazon S3 destination |
| Tạo archive ở định dạng Datadog có thể dùng lại | Datadog Archives destination |

Datadog Archives destination cung cấp định dạng archive có thể rehydrate; Amazon S3 destination phục vụ các định dạng như JSON hoặc Parquet. Không suy ra một object bất kỳ trong S3 tự trở thành Datadog archive có thể tìm hoặc rehydrate. [Tài liệu Datadog Archives Destination](https://docs.datadoghq.com/observability_pipelines/destinations/datadog_archives/)

### Kiểm tra lại xử lý phía sau destination

Log đã tới Datadog còn có thể chịu pipeline, index filter, exclusion và chính sách truy vấn ở đó.

Bởi vậy:

```text
Worker đã gửi
≠
Mọi người đều tìm được log trong mọi index
```

Khi có tag hoặc hành vi dành riêng cho đường Agent và Observability Pipelines trong tổ chức, đối chiếu tài liệu destination và các cấu hình phía Log Management trước khi chuyển tuyến. Đừng chỉ kiểm tra source rồi bỏ qua những bước sau intake.

## 11. Cung cấp định danh và giá trị cấu hình đúng chỗ

Một pipeline thường có hai nhóm cấu hình:

| Nhóm | Ví dụ | Nơi cần kiểm tra |
|---|---|---|
| Định nghĩa pipeline | Source, processor, destination, filter | UI, API hoặc Terraform của pipeline |
| Cấu hình chạy Worker | Pipeline ID, site, thông tin xác thực, giá trị endpoint | Môi trường triển khai Worker và cơ chế secrets |

Worker cần thông tin nhận diện pipeline và site phù hợp; hướng dẫn cài đặt cũng yêu cầu API key đáp ứng điều kiện Remote Configuration. [Tài liệu Install the Worker](https://docs.datadoghq.com/observability_pipelines/configuration/install_the_worker/)

Không sao chép một lệnh cài của pipeline khác rồi chỉ sửa tên hiển thị. Pipeline ID mới quyết định Worker gắn với cấu hình nào.

### Secret identifier khác giá trị thực

Ví dụ:

```text
Định danh nhập khi cấu hình:
SOURCE_DATADOG_AGENT_ADDRESS

Biến môi trường mặc định tương ứng:
DD_OP_SOURCE_DATADOG_AGENT_ADDRESS

Giá trị lab của biến:
0.0.0.0:8282
```

Cơ chế secrets cho phép Worker lấy giá trị từ giải pháp được hỗ trợ. Nếu chọn biến môi trường với định danh tùy chỉnh, tài liệu mô tả quy tắc đặt tên tương ứng cho Worker. [Tài liệu Secrets Management](https://docs.datadoghq.com/observability_pipelines/configuration/secrets_management/)

Một số endpoint không phải bí mật nhưng vẫn được cung cấp theo cùng cơ chế tham chiếu. Hãy đọc ý nghĩa từng ô trong giao diện thay vì suy từ chữ “address” hoặc “secret”.

Nếu có nhiều source hay destination cùng loại nhưng cần giá trị khác nhau, dùng các định danh riêng theo hướng dẫn. Một biến mặc định không thể đại diện đồng thời cho hai endpoint khác nhau.

Không đưa API key hoặc password thật vào tài liệu bài tập, message log hay ảnh chụp dùng để bàn giao.

## 12. Dựng và triển khai luồng lab trong giao diện

Datadog hỗ trợ cấu hình pipeline qua UI, API hoặc Terraform. Bài thực hành dùng UI để dễ quan sát đường dữ liệu. [Tài liệu Set Up Pipelines](https://docs.datadoghq.com/observability_pipelines/configuration/set_up_pipelines/)

Trình tự đề xuất:

1. Tạo pipeline log trong môi trường lab.
2. Chọn source Datadog Agent.
3. Xác định listener và cơ chế cung cấp giá trị lúc Worker chạy.
4. Thêm Edit Fields vào nhóm processor.
5. Dùng filter `*` và thêm `pipeline_lab=connect-v1`.
6. Chọn Datadog Logs destination.
7. Kiểm tra đường nối từ source qua processor tới destination.
8. Hoàn tất phần cài Worker phù hợp nền tảng.
9. Xác nhận Worker đang chạy đúng pipeline và cấu hình.
10. Chuyển một Agent lab sang URL Worker.
11. Tạo sự kiện thử và kiểm chứng kết quả.

Cấu hình hiển thị trên canvas và cấu hình đang chạy cần được đối chiếu bằng trạng thái triển khai hoặc thông tin phiên bản phù hợp.

Nếu dùng API hoặc Terraform sau này, bắt đầu từ schema hiện tại hoặc cấu hình được export từ sản phẩm. Không giả định một ví dụ YAML của phiên bản cũ còn là định dạng cấu hình đúng cho luồng đang dùng.

### Khi đổi endpoint hoặc secrets

Thay đổi giá trị môi trường source hoặc destination có thể cần cập nhật trực tiếp ở Worker. Tài liệu cập nhật pipeline nêu các thay đổi source, destination hoặc secrets tương ứng cần restart Worker để có hiệu lực. [Tài liệu Update Existing Pipelines](https://docs.datadoghq.com/observability_pipelines/configuration/update_existing_pipelines/)

Vì vậy, sau khi đổi endpoint, phải kiểm tra cả giá trị được triển khai lẫn trạng thái Worker sau áp dụng. Bấm lưu một ô trong UI chưa chứng minh tiến trình đã dùng endpoint mới.

## 13. Kiểm chứng bằng một tập sự kiện nhận diện được

Tạo một số dòng log thử qua nguồn mà Agent đang thu:

```text
OPWLABCONNECT42 seq=1 kind=info
OPWLABCONNECT42 seq=2 kind=warning
OPWLABCONNECT42 seq=3 kind=error
```

Đây là nội dung thử, không phải lệnh gửi dữ liệu. Dùng nguồn log lab của ứng dụng để tạo từng dòng và xác nhận Agent đã đọc được.

Ở đích Datadog, tìm trong cửa sổ gần thời điểm thử:

```text
service:opw-lab OPWLABCONNECT42
```

Sau đó kiểm tra thuộc tính:

```text
service:opw-lab @pipeline_lab:"connect-v1" OPWLABCONNECT42
```

Mục tiêu quan sát:

| Kiểm tra | Ý nghĩa |
|---|---|
| Message thử xuất hiện | Có dữ liệu phù hợp ở đích |
| Có pipeline_lab đúng | Có bằng chứng bước Add field đã tác động |
| Service còn đúng | Metadata phục vụ điều tra được giữ theo mong muốn |
| Các seq dự kiến có mặt | Không bỏ sót rõ ràng trong tập thử |
| Không có cùng seq lặp ngoài dự kiến | Chưa thấy dấu hiệu trùng trong phạm vi thử |
| Timestamp và time range hợp lý | Không nhầm dữ liệu cũ hoặc cửa sổ khác |

Nếu source hoặc nhóm processor đang nhận các dữ liệu khác, tổng số event của component có thể lớn hơn ba. Dùng marker để phân biệt tập thử thay vì kỳ vọng mọi counter toàn pipeline phải bằng số dòng vừa tạo.

### Kiểm tra các điểm dừng trong đường đi

```text
Ứng dụng đã ghi
    → Agent đã đọc
    → Source Worker nhận event
    → Processor xử lý event phù hợp
    → Destination gửi event
    → Đích lưu hoặc cho phép tìm event
```

Chỉ xác nhận được một điểm không chứng minh tất cả điểm sau đều hoàn tất.

## 14. Dùng telemetry của component để khoanh vùng

Các metric như `pipelines.component_received_events_total` và `pipelines.component_sent_events_total` giúp xem event vào và ra ở component. Có thể chia theo pipeline, Worker và component phù hợp. [Tài liệu Pipelines Usage Metrics](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/pipeline_usage_metrics/)

Tài liệu lưu ý metric kết thúc bằng `_total` báo số đếm cho từng khoảng, không phải một counter thô luôn tăng đơn điệu. Đọc metadata và kiểu metric trước khi tự áp dụng derivative hoặc rate. [Tài liệu Pipelines Usage Metrics](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/pipeline_usage_metrics/)

Ví dụ khoanh vùng:

| Quan sát | Hướng điều tra tiếp |
|---|---|
| Source không nhận event | Agent, DNS, listener, port, giao thức |
| Source nhận nhưng processor không tác động | Filter, vị trí trường, thứ tự hoặc cấu hình chưa áp dụng |
| Processor có đầu ra nhưng destination báo lỗi | Endpoint đích, quyền, xác thực, hạn mức |
| Destination gửi nhưng Explorer không thấy | Site/tổ chức, thời gian, schema, index và quyền truy vấn |
| Nhận nhiều hơn dự kiến | Đường gửi song song, replay, nhánh hoặc vòng thu thập |
| Buffer tăng, gửi chậm | Khả năng xử lý, lỗi đích hoặc backpressure cần kiểm tra |

Số event ở các điểm không bắt buộc bằng nhau trong mọi pipeline. Filter, sampling, reduce, fan-out và các processor khác có thể làm thay đổi số lượng theo thiết kế.

Với luồng lab Add field không chủ đích giảm hoặc nhân event, sai khác đáng kể là tín hiệu cần điều tra, không tự khẳng định nguyên nhân.

## 15. Mở rộng thành nhiều nhánh mà giữ rõ ý nghĩa

Sau khi luồng tối thiểu hoạt động, có thể bổ sung đích hoặc bộ xử lý theo nhu cầu.

Ví dụ thiết kế:

```mermaid
flowchart LR
    S["Source lab"] --> A["Nhánh vận hành: xử lý cần thiết"]
    S --> B["Nhánh lưu trữ: xử lý cần thiết"]
    A --> D["Datadog Logs"]
    B --> E["Destination lưu trữ được chọn"]
```

Trước khi cấu hình, trả lời:

- Event nào đi từng nhánh?
- Có được phép cùng một event đi cả hai không?
- Bộ xử lý ở nhánh này có tác động tới đầu ra nhánh kia theo cấu trúc thực tế không?
- Dữ liệu nào phải được xử lý trước khi tới từng đích?
- Khi một đích chậm, quan sát hành vi buffer và lỗi ở đâu?
- Cách đếm kiểm chứng có tính đến số bản gửi ở các nhánh không?

Không dùng sơ đồ fan-out như bằng chứng rằng các filter tự tạo thành các tập không chồng lấn.

### Tắt processor không có nghĩa ngừng destination

Tài liệu cấu hình nêu rằng tắt các processor liên quan không tự tắt destination; Worker vẫn có thể tiếp tục gửi tới destination đó. Muốn dừng đường gửi, phải điều chỉnh destination hoặc đường cấu hình tương ứng theo cách được hỗ trợ. [Tài liệu Set Up Pipelines](https://docs.datadoghq.com/observability_pipelines/configuration/set_up_pipelines/)

Điều này đặc biệt quan trọng khi một bước xử lý là điều kiện bắt buộc trước khi gửi dữ liệu ra ngoài nhánh.

Sau mỗi thay đổi, tạo marker thử mới hoặc phiên thử mới để phân biệt dữ liệu trước và sau triển khai.

## 16. Bài tập và hồ sơ bàn giao

### Bài tập A — luồng tối thiểu

Thiết kế và kiểm chứng:

```text
Datadog Agent source
→ Add field pipeline_lab=connect-v1
→ Datadog Logs destination
```

Cần nộp:

1. Tên và phiên bản Worker đang dùng.
2. Source, listener và URL Agent truy cập.
3. Processor, filter, trường thêm.
4. Destination và tổ chức/site đích.
5. Marker sự kiện thử.
6. Bằng chứng event tới đích và có thuộc tính xử lý.
7. Những lỗi hoặc giới hạn còn quan sát được.

Không cần ghi giá trị secrets thật trong hồ sơ.

### Bài tập B — filter không khớp

Đổi filter của Add field sang một service khác không có trong tập thử. Event còn tới destination nhưng không có trường mới có hợp lý không?

Có thể hợp lý với semantics của processor: event không khớp được bỏ qua bước thêm trường và tiếp tục. Cần kiểm tra đúng loại processor, không suy ra nó đã bị loại chỉ vì không được biến đổi.

### Bài tập C — parser và đường dẫn

Thêm Parse JSON cho message chứa `event_name`, rồi một bước sau tìm `event_name` ở gốc. Tại sao có thể không khớp?

Kết quả parse được đặt tại trường đã parse, nên cần kiểm tra `message.event_name` hoặc thiết kế bước chuyển trường phù hợp.

### Bài tập D — chọn đúng destination lưu trữ

Đã có một bucket S3 chứa JSON do pipeline ghi. Có thể mặc nhiên dùng nó như Datadog archive để rehydrate không?

Không. Cần kiểm tra định dạng, connector và cấu hình archive phù hợp; tên dịch vụ lưu trữ không đủ để bảo đảm khả năng dùng lại theo Datadog Archives.

### Câu hỏi tự kiểm tra

1. Source, processor và destination thỏa thuận những gì về dữ liệu?
2. Vì sao cùng dùng HTTP chưa đủ chứng minh hai thành phần tương thích?
3. Bind address khác URL Agent truy cập như thế nào?
4. Vì sao Worker phải được gắn đúng pipeline ID?
5. Secret identifier khác giá trị thực ở đâu?
6. Filter của Add field khác Filter Processor thế nào?
7. Vì sao query trong Worker cần dựa trên schema ở thời điểm đó?
8. Sau Parse JSON, trường con nằm ở đâu?
9. Vì sao destination gửi thành công chưa đủ để mọi người tìm thấy log trong Explorer?
10. Tắt các processor có ngừng đường gửi ra destination không?
11. Marker thử và telemetry component bổ sung cho nhau thế nào?
12. Khi thêm nhánh, cần thay đổi cách đối soát số event ra sao?

Bạn đã nắm được chủ đề khi có thể chọn đúng connector được hỗ trợ, giải thích từng hợp đồng trên đường dữ liệu và xác nhận một event đã được xử lý rồi tới đúng đích.