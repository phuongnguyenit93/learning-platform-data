# Vai trò Elastic Agent, Beats, Logstash và ứng dụng khi đưa dữ liệu vào

Một cụm Elasticsearch chỉ tìm kiếm và phân tích được dữ liệu đã được đưa vào đúng cách. Trong hệ thống thực tế, dữ liệu thường đến từ nhiều nguồn: log trên máy chủ, metric của hạ tầng, sự kiện mạng, audit log và sự kiện nghiệp vụ do ứng dụng phát sinh. Mỗi nguồn có định dạng, tốc độ và yêu cầu xử lý khác nhau. Vì vậy, luồng ingest thường gồm nhiều thành phần phối hợp thay vì để mọi nguồn ghi trực tiếp vào Elasticsearch.

Elastic Agent, Beats, Logstash và ứng dụng đảm nhiệm những phần việc khác nhau trong luồng đó. Elastic Agent hoặc Beats thu thập dữ liệu tại nơi phát sinh; Logstash tiếp nhận và xử lý dữ liệu tập trung; ứng dụng phát sự kiện nghiệp vụ mà nó hiểu rõ; còn Elasticsearch tiếp nhận document, chạy ingest pipeline nếu được cấu hình rồi lập chỉ mục. Hiểu ranh giới này giúp chọn đúng thành phần, tránh xử lý trùng lặp và xác định được nơi cần kiểm tra khi dữ liệu bị thiếu.

## 1. Nhìn luồng ingest như một chuỗi trách nhiệm

Một luồng phổ biến có thể được mô tả như sau:

```mermaid
flowchart LR
    S[Máy chủ, container, dịch vụ và ứng dụng] --> A[Elastic Agent hoặc Beats]
    S --> APP[Ứng dụng phát sự kiện nghiệp vụ]
    A -->|Gửi trực tiếp| ES[Elasticsearch]
    A -->|Gửi qua mạng| L[Logstash]
    APP -->|Bulk API hoặc client| ES
    APP -->|Gửi sự kiện| L
    L --> ES
    ES --> P[Ingest pipeline]
    P --> I[Data stream hoặc index]
```

Sơ đồ trên thể hiện các lựa chọn thường gặp, không phải mọi hệ thống đều cần tất cả thành phần. Một Agent có thể gửi thẳng đến Elasticsearch khi việc thu thập và xử lý tại Elasticsearch đã đáp ứng yêu cầu. Một hệ thống khác có thể đặt Logstash ở giữa để chuẩn hóa nhiều nguồn, định tuyến sang nhiều đích hoặc hấp thụ lưu lượng trước khi ghi. Ứng dụng cũng có thể gửi sự kiện trực tiếp bằng Elasticsearch client hoặc thông qua một tầng trung gian.

Nên phân biệt bốn công việc:

| Công việc | Câu hỏi cần trả lời | Thành phần thường đảm nhiệm |
|---|---|---|
| Thu thập | Dữ liệu nằm ở file, journal, hệ điều hành hay endpoint nào? | Elastic Agent, Beats, ứng dụng |
| Vận chuyển và đệm | Làm sao chuyển dữ liệu ổn định qua mạng, xử lý khi đích chậm? | Agent/Beats, Logstash, message broker hoặc hàng đợi của ứng dụng |
| Biến đổi và định tuyến | Cần parse, chuẩn hóa, làm giàu hoặc phân luồng dữ liệu ra sao? | Logstash và Elasticsearch ingest pipeline; một phần có thể thực hiện ở Agent/Beats hoặc ứng dụng |
| Lập chỉ mục | Lưu document vào data stream/index nào và áp dụng mapping nào? | Elasticsearch |

Không có quy tắc bắt buộc mọi dữ liệu phải đi qua Logstash. Chọn số tầng vừa đủ với yêu cầu về độ phức tạp, lưu lượng, khả năng vận hành và độ tin cậy.

## 2. Elastic Agent: một agent thống nhất để thu thập dữ liệu

Elastic Agent là tiến trình agent thống nhất của Elastic, có thể thu thập nhiều loại telemetry như log, metric và dữ liệu bảo mật thông qua các integration. Thay vì cài và quản lý nhiều tiến trình riêng cho từng loại dữ liệu, quản trị viên có thể dùng một Agent trên máy chủ rồi cấu hình những integration cần thiết.

Elastic Agent thường được quản lý tập trung bằng Fleet trong Kibana. Fleet phân phối policy, cấu hình integration và output đến các Agent đã enroll. Fleet Server là thành phần điều phối việc quản lý và giao tiếp điều khiển với Agent; nó không phải là Logstash và cũng không phải nơi mặc định xử lý toàn bộ event trước khi chúng đến Elasticsearch.

Có hai cách triển khai chính:

- **Fleet-managed:** Agent enroll vào Fleet và nhận policy từ Kibana/Fleet Server. Cách này thuận tiện khi có nhiều máy chủ, cần thay đổi cấu hình tập trung và theo dõi trạng thái Agent.
- **Standalone:** cấu hình Agent trực tiếp trong file cấu hình trên máy. Cách này phù hợp với môi trường nhỏ, môi trường cần quản lý cấu hình bằng công cụ triển khai riêng hoặc nơi không dùng Fleet.

Output xác định Agent gửi dữ liệu đến đâu. Trong các mô hình phổ biến, output có thể trỏ đến Elasticsearch hoặc Logstash. Với Fleet-managed Agent, output được cấu hình trong phần quản lý Fleet; với standalone Agent, cấu hình được khai báo trong file cấu hình của Agent. Ví dụ cấu hình standalone tối giản để gửi đến Logstash:

```yaml
outputs:
  default:
    type: logstash
    hosts: ["logstash.internal:5044"]
```

Đây là ví dụ minh họa phần output; cấu hình triển khai thực tế còn phụ thuộc integration, xác thực, TLS và phiên bản Elastic Agent đang dùng.

Elastic Agent phù hợp khi cần một cách triển khai thống nhất cho nhiều loại dữ liệu, policy tập trung và tích hợp được đóng gói sẵn. Cần kiểm tra từng integration để biết dữ liệu được parse ở Agent, được chuyển qua Logstash hay dựa vào ingest pipeline được cài trong Elasticsearch.

## 3. Beats: các shipper chuyên biệt, gọn nhẹ

Beats là tập hợp các shipper nhẹ, mỗi Beat tập trung vào một nhóm dữ liệu. Các Beat thường được triển khai gần nguồn dữ liệu để đọc file, thu thập metric hoặc theo dõi sự kiện rồi gửi đến Elasticsearch hay Logstash.

Một số Beats thường gặp:

| Beat | Dữ liệu chính | Ví dụ sử dụng |
|---|---|---|
| Filebeat | Log từ file và các nguồn log được hỗ trợ | Đọc log Nginx, ứng dụng Java hoặc log container |
| Metricbeat | Metric hệ điều hành và dịch vụ | CPU, memory, filesystem, metric của máy chủ hoặc database |
| Packetbeat | Lưu lượng và giao dịch mạng được hỗ trợ | Quan sát giao tiếp giữa các dịch vụ |
| Winlogbeat | Windows Event Log | Thu thập sự kiện hệ điều hành Windows |
| Auditbeat | Dữ liệu audit và hoạt động hệ thống | Theo dõi thay đổi file hoặc hoạt động người dùng theo cấu hình |
| Heartbeat | Kiểm tra tính sẵn sàng của endpoint | Theo dõi HTTP, TCP hoặc ICMP endpoint |

Ví dụ Filebeat đọc log từ một thư mục và gửi về Logstash:

```yaml
filebeat.inputs:
  - type: filestream
    id: orders-api-logs
    paths:
      - /var/log/orders/*.log

output.logstash:
  hosts: ["logstash.internal:5044"]
```

Khi gửi trực tiếp đến Elasticsearch, cấu hình output sẽ dùng `output.elasticsearch` thay cho `output.logstash`. Filebeat cũng có processor để xử lý một số trường ngay tại nguồn. Một số module của Beats cung cấp cấu hình thu thập và pipeline liên quan, giúp giảm công việc parse thủ công; cần triển khai đúng các thành phần setup tương ứng để pipeline tồn tại trong Elasticsearch.

Elastic Agent và Beats có phần chức năng giao nhau. Với triển khai mới cần quản lý tập trung nhiều integration, nên đánh giá Elastic Agent trước. Beats vẫn hữu ích khi hệ thống hiện tại đã vận hành ổn định với cấu hình Beats, cần một shipper chuyên biệt hoặc đang phụ thuộc vào module và quy trình có sẵn. Tránh bật hai agent cùng thu thập một nguồn nếu chưa có chủ đích, vì điều đó có thể tạo event trùng lặp và làm tăng chi phí lưu trữ.

## 4. Logstash: tầng xử lý và định tuyến tập trung

Logstash là data processing pipeline phía máy chủ. Một pipeline Logstash có ba phần chính:

- **Input:** nhận dữ liệu từ Beats, TCP, HTTP, Kafka, file hoặc plugin nguồn khác.
- **Filter:** parse, đổi kiểu dữ liệu, chuẩn hóa timestamp, làm giàu và loại bỏ trường không cần thiết.
- **Output:** gửi dữ liệu đến Elasticsearch, message broker, object storage hoặc đích được plugin hỗ trợ.

Ví dụ dưới đây nhận event từ Beats, chuẩn hóa một trường thời gian và gửi đến Elasticsearch thông qua ingest pipeline tên `orders-normalize`:

```ruby
input {
  beats {
    port => 5044
  }
}

filter {
  if [event][dataset] == "orders.api" {
    date {
      match => ["timestamp", "ISO8601"]
      target => "@timestamp"
    }
    mutate {
      add_field => { "service.environment" => "production" }
    }
  }
}

output {
  elasticsearch {
    hosts => ["https://elasticsearch.internal:9200"]
    index => "orders-%{+YYYY.MM.dd}"
    pipeline => "orders-normalize"
  }
}
```

Ví dụ chỉ minh họa cấu trúc input/filter/output. Trong môi trường thật, cần cấu hình xác thực, CA/TLS, quy tắc index hoặc data stream và xử lý lỗi phù hợp. Tên pipeline ở output phải tồn tại trong Elasticsearch; nếu không, thao tác ghi có thể thất bại.

Logstash hữu ích khi cần một hoặc nhiều khả năng sau:

- Kết hợp dữ liệu từ nhiều giao thức hoặc nhiều nguồn khác nhau.
- Dùng filter phong phú để parse log không đồng nhất, làm giàu dữ liệu hoặc chuẩn hóa trước khi ghi.
- Định tuyến event theo điều kiện đến nhiều index, data stream hoặc hệ thống đích.
- Đặt một tầng trung gian để tách nhịp phát dữ liệu của producer khỏi nhịp tiếp nhận của Elasticsearch.
- Quản lý pipeline tập trung và mở rộng năng lực xử lý độc lập với cụm Elasticsearch.

Logstash có chi phí vận hành riêng: cần cấp tài nguyên JVM, theo dõi plugin, quản lý cấu hình và giám sát hàng đợi. Persistent Queue có thể lưu event xuống đĩa để tăng khả năng chịu lỗi khi Logstash hoặc đích tạm thời gián đoạn. Dead Letter Queue (DLQ) có thể giữ một số event không xử lý được theo các điều kiện được hỗ trợ, nhưng không thay thế việc giám sát lỗi và thiết kế retry.

## 5. Ứng dụng: phát sự kiện nghiệp vụ bằng ngữ nghĩa mà ứng dụng hiểu

Ứng dụng thường là nguồn dữ liệu tốt nhất cho những sự kiện chỉ nó mới hiểu rõ, chẳng hạn `order.created`, `payment.failed`, `shipment.dispatched` hoặc `user.signed_in`. Ứng dụng biết sự kiện xảy ra khi nào, thực thể nào liên quan và các thuộc tính nghiệp vụ có ý nghĩa gì. Nó có thể gửi event bằng Elasticsearch client hoặc REST API.

Với lưu lượng thấp, một request index có thể đủ. Với lưu lượng lớn, nên dùng Bulk API để gửi nhiều document trong một request, giảm overhead mạng và tăng hiệu quả. Ví dụ gửi một event vào data stream đã được tạo sẵn:

```http
POST /logs-orders-prod/_bulk
{ "create": {} }
{ "@timestamp": "2026-11-29T10:00:00Z", "service": { "name": "orders-api" }, "event": { "dataset": "orders.api" }, "message": "Order accepted", "order": { "id": "ord-7842" } }
```

Data stream cần có index template phù hợp và trường `@timestamp` kiểu `date`. Khi ghi vào data stream, Bulk API dùng action `create`. Với index thông thường, có thể dùng các action phù hợp với yêu cầu ghi và cập nhật document.

Ứng dụng cần xử lý kết quả Bulk theo từng item. Một request Bulk có thể thành công ở cấp HTTP nhưng một số item bên trong vẫn thất bại. Khi gặp lỗi tạm thời như quá tải hoặc bị từ chối, ứng dụng nên retry có giới hạn và backoff; lỗi mapping hoặc dữ liệu sai cần được ghi nhận để sửa dữ liệu hoặc schema, không retry vô hạn. Nếu yêu cầu không được mất event khi Elasticsearch ngừng hoạt động, hãy cân nhắc transactional outbox, message broker hoặc hàng đợi bền vững thay vì chỉ giữ event trong bộ nhớ của tiến trình ứng dụng.

Không nên để mỗi request nghiệp vụ của người dùng phải chờ một lần ghi Elasticsearch nếu độ trễ của thao tác tìm kiếm không phải điều kiện bắt buộc để hoàn tất nghiệp vụ. Một mô hình bất đồng bộ thường giúp ứng dụng ít phụ thuộc hơn vào trạng thái tức thời của cụm tìm kiếm.

## 6. Phân chia xử lý giữa Agent/Beats, Logstash và ingest pipeline

Elasticsearch ingest pipeline chạy trong quá trình ingest document, trước khi document được lập chỉ mục. Pipeline gồm các processor như `set`, `rename`, `remove`, `date`, `grok`, `geoip` và nhiều processor khác. Pipeline phù hợp cho bước chuẩn hóa gần nơi lưu trữ, đặc biệt khi nhiều producer cần dùng chung một quy tắc.

Có thể phân chia trách nhiệm theo hướng sau:

| Nơi xử lý | Nên đặt ở đây | Tránh đặt ở đây khi |
|---|---|---|
| Elastic Agent/Beats | Thu thập, lọc đơn giản, gắn metadata tại nguồn và xử lý định dạng phổ biến | Logic biến đổi phức tạp cần dùng chung cho nhiều producer hoặc phải quản lý tập trung ở nhiều hệ thống |
| Logstash | Parse phức tạp, kết hợp nguồn, enrichment, điều kiện định tuyến và chuyển đổi giao thức | Chỉ cần một vài bước chuẩn hóa đơn giản mà ingest pipeline đã đáp ứng |
| Elasticsearch ingest pipeline | Chuẩn hóa cuối, parse trường dùng chung, thêm metadata ingest và bảo đảm quy tắc trước khi lập chỉ mục | Cần điều phối luồng nhiều đích hoặc xử lý phụ thuộc dịch vụ ngoài theo cách mà processor không hỗ trợ |
| Ứng dụng | Tạo sự kiện nghiệp vụ, xác định ý nghĩa trường và kiểm tra quy tắc nghiệp vụ | Muốn dùng ứng dụng làm bộ thu thập log/metric tổng quát cho toàn bộ hạ tầng |

Ví dụ tạo pipeline chuẩn hóa event:

```http
PUT _ingest/pipeline/orders-normalize
{
  "description": "Normalize events from the orders service",
  "processors": [
    {
      "set": {
        "field": "event.ingested",
        "value": "{{{_ingest.timestamp}}}"
      }
    },
    {
      "date": {
        "field": "event.created",
        "target_field": "@timestamp",
        "formats": ["ISO8601"],
        "if": "ctx.event != null && ctx.event.created != null"
      }
    },
    {
      "set": {
        "field": "service.name",
        "value": "orders-api",
        "override": false
      }
    }
  ]
}
```

Trước khi áp dụng pipeline cho dữ liệu thật, hãy mô phỏng bằng API `_simulate`:

```http
POST _ingest/pipeline/orders-normalize/_simulate
{
  "docs": [
    {
      "_source": {
        "event": {
          "created": "2026-11-29T10:00:00Z"
        },
        "message": "Order accepted"
      }
    }
  ]
}
```

Pipeline có thể được chọn theo từng request bằng tham số `pipeline`, được đặt làm `index.default_pipeline` trong index settings hoặc được cấu hình trong output của Logstash. `index.default_pipeline` được dùng khi request không chỉ định pipeline khác. Nếu index có `index.final_pipeline`, final pipeline tiếp tục chạy sau pipeline được chọn cho request. Vì vậy, khi điều tra một document bị biến đổi, cần kiểm tra cả pipeline ở request, default pipeline và final pipeline.

Có thể gắn pipeline mặc định cho một nhóm index thông qua index template:

```http
PUT _index_template/orders-logs-template
{
  "index_patterns": ["logs-orders-*"] ,
  "data_stream": {},
  "template": {
    "settings": {
      "index.default_pipeline": "orders-normalize"
    },
    "mappings": {
      "properties": {
        "@timestamp": { "type": "date" }
      }
    }
  }
}
```

Template trên minh họa cách gắn pipeline mặc định cho data stream khớp pattern. Trong hệ thống thật, hãy bổ sung mapping cho các trường nghiệp vụ, kiểm tra thứ tự ưu tiên giữa những template có pattern giao nhau và bảo đảm pipeline được tạo trước khi producer gửi dữ liệu.

Điểm quan trọng là tránh parse cùng một trường ở nhiều tầng. Ví dụ, nếu Filebeat đã biến chuỗi thời gian thành `@timestamp`, Logstash và ingest pipeline không nên tiếp tục diễn giải lại trường đó nếu không có yêu cầu rõ ràng. Mỗi bước biến đổi nên có chủ sở hữu, đầu vào và đầu ra xác định để dễ kiểm thử và truy vết.

## 7. Chọn thành phần theo tình huống

| Tình huống | Cách triển khai nên cân nhắc | Lý do |
|---|---|---|
| Thu thập log, metric và dữ liệu bảo mật trên nhiều máy chủ, cần policy tập trung | Elastic Agent + Fleet | Một agent và cơ chế quản lý tập trung cho nhiều integration |
| Hệ thống đang dùng Filebeat/Metricbeat ổn định | Tiếp tục Beats hoặc lập kế hoạch chuyển đổi có kiểm soát | Tránh thay đổi đồng loạt khi cấu hình hiện tại vẫn đáp ứng yêu cầu |
| Log có nhiều định dạng, cần parse và định tuyến theo điều kiện | Beats/Agent → Logstash → Elasticsearch | Logstash cung cấp filter và output linh hoạt |
| Ứng dụng phát domain event có schema rõ ràng, lưu lượng vừa phải | Ứng dụng → Elasticsearch Bulk API → ingest pipeline | Ít tầng, ứng dụng kiểm soát ngữ nghĩa event |
| Event cần được đệm bền vững, nhiều consumer hoặc nhiều đích | Ứng dụng/Agent → message broker → Logstash hoặc consumer → Elasticsearch | Tách producer và consumer, cho phép xử lý lại và mở rộng độc lập |
| Chỉ cần chuẩn hóa vài trường trước khi lập chỉ mục | Producer → Elasticsearch ingest pipeline | Giữ logic chuẩn hóa dùng chung ở nơi lập chỉ mục |

Một số kiến trúc mẫu:

**Thu thập telemetry máy chủ:** Elastic Agent được Fleet quản lý, đọc log và metric theo integration, sau đó gửi thẳng đến Elasticsearch. Ingest pipeline của integration hoặc pipeline do hệ thống cấu hình chuẩn hóa event trước khi ghi vào data stream.

**Xử lý log tập trung:** Filebeat hoặc Elastic Agent đọc log trên máy chủ và gửi đến Logstash. Logstash parse định dạng riêng, gắn metadata môi trường, định tuyến theo dịch vụ rồi gửi đến Elasticsearch. Ingest pipeline đảm nhiệm những bước chuẩn hóa cuối dùng chung.

**Sự kiện nghiệp vụ:** ứng dụng phát event có schema ổn định. Với yêu cầu đơn giản, ứng dụng dùng Bulk API để gửi vào data stream. Khi cần đệm, phát lại hoặc phân phối cho nhiều hệ thống, ứng dụng ghi vào broker; một consumer hoặc Logstash chuyển event sang Elasticsearch.

## 8. Độ tin cậy, bảo mật và khả năng quan sát

Một pipeline ingest cần được thiết kế cho cả lúc hệ thống bình thường lẫn lúc một thành phần bị chậm hoặc mất kết nối.

- **Xử lý retry có giới hạn:** lỗi mạng và phản hồi quá tải có thể tạm thời. Dùng backoff, giới hạn số lần retry và theo dõi số event bị loại bỏ. Với Bulk API, kiểm tra lỗi từng item thay vì chỉ nhìn mã HTTP của request.
- **Chọn nơi đệm phù hợp:** Agent/Beats, Logstash Persistent Queue hoặc message broker có thể giúp hấp thụ gián đoạn tùy kiến trúc và cấu hình. Không giả định hàng đợi trong bộ nhớ bảo đảm dữ liệu không mất khi tiến trình hoặc máy chủ dừng đột ngột.
- **Kiểm soát trùng lặp:** retry có thể khiến cùng một event được gửi nhiều lần. Xác định yêu cầu idempotency, khóa sự kiện và cách xử lý bản ghi trùng ở producer hoặc consumer. Không mặc định `_id` đơn lẻ sẽ khử trùng lặp xuyên qua mọi lần rollover của data stream.
- **Quản lý schema:** thống nhất kiểu dữ liệu và tên trường giữa các producer. Một trường lúc là số, lúc là chuỗi có thể gây mapping conflict và làm hỏng một phần batch.
- **Bảo vệ đường truyền:** bật TLS, xác thực bằng API key hoặc thông tin xác thực phù hợp, cấp quyền tối thiểu cho từng agent, pipeline và ứng dụng. Không cấp quyền quản trị cụm cho tiến trình chỉ cần ghi vào một data stream.
- **Theo dõi từng tầng:** kiểm tra trạng thái Agent/Fleet, số event và queue của Logstash, lỗi output, thống kê ingest pipeline, bulk rejection và trạng thái shard/index trong Elasticsearch. Gắn `service.name`, `event.dataset`, `event.id` hoặc correlation ID phù hợp để lần theo một event qua các tầng.

## 9. Cách khoanh vùng khi dữ liệu không xuất hiện

Khi một event không có trong kết quả tìm kiếm, kiểm tra theo chiều từ nguồn đến đích:

1. **Nguồn có phát dữ liệu không?** Xác nhận file log được tạo, quyền đọc file, endpoint còn hoạt động hoặc ứng dụng đã phát event.
2. **Agent/Beat có thu thập không?** Kiểm tra policy, integration, input path, trạng thái tiến trình và log của agent. Với Fleet-managed Agent, kiểm tra Agent đã nhận policy mới chưa.
3. **Output có kết nối được không?** Kiểm tra DNS, firewall, TLS, chứng thư, thông tin xác thực và quyền ghi. Xác định output đang trỏ thẳng đến Elasticsearch hay Logstash.
4. **Nếu có Logstash, event có qua input và filter không?** Kiểm tra pipeline đã được nạp, cổng input, điều kiện filter, queue, DLQ và log lỗi plugin.
5. **Elasticsearch có nhận được request không?** Xem lỗi Bulk item, mapping rejection, quyền truy cập và trạng thái cụm. Một request thành công không có nghĩa mọi item đều thành công.
6. **Ingest pipeline có làm thất bại hoặc thay đổi document không?** Chạy `_simulate`, xem pipeline được gọi ở request hay cấu hình index, rồi kiểm tra `index.default_pipeline` và `index.final_pipeline` nếu có.
7. **Đang tìm đúng nơi chưa?** Xác nhận tên data stream/index, namespace, thời gian `@timestamp`, bộ lọc truy vấn và khoảng thời gian tìm kiếm.

Khi triển khai một luồng mới, hãy thử bằng một event đại diện trước, xác nhận document sau ingest có đúng trường và kiểu dữ liệu, sau đó mới tăng lưu lượng. Lưu lại một event mẫu ở đầu vào và đầu ra của từng tầng sẽ giúp so sánh nhanh khi có thay đổi cấu hình.

