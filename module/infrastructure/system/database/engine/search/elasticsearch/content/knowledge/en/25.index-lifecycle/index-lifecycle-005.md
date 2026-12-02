# Data Stream Lifecycle và phạm vi áp dụng theo kiểu triển khai

## 1. Bài toán quản lý vòng đời dữ liệu chuỗi thời gian

Log, metric và event thường được ghi liên tục. Theo thời gian, dữ liệu mới cần tốc độ ghi và truy vấn cao, còn dữ liệu cũ được truy cập ít hơn hoặc chỉ cần giữ trong một khoảng thời gian phục vụ điều tra, báo cáo và tuân thủ.

Nếu giữ tất cả dữ liệu trong một index mãi mãi, index sẽ lớn dần, shard khó quản lý và chi phí lưu trữ tăng. Nếu tự tạo index theo ngày rồi tự xóa index cũ bằng cron job, ứng dụng phải tự quản lý rollover, thời hạn lưu trữ, lỗi thao tác và trạng thái từng index.

Elasticsearch có hai cơ chế quản lý vòng đời thường gặp:

- **Index Lifecycle Management (ILM)**: quản lý index và data stream backing indices qua các phase như hot, warm, cold, frozen và delete.
- **Data Stream Lifecycle (DSL)**: cơ chế built-in tập trung vào data stream, tự động rollover, tối ưu segment, downsample time series và áp dụng retention.

Bài học này tập trung vào Data Stream Lifecycle và phạm vi sử dụng theo kiểu triển khai Elasticsearch. Điểm quan trọng là DSL quản lý **data stream**, không quản lý một index độc lập; còn ILM có thể quản lý cả index riêng lẻ lẫn data stream backing indices.

Bài học thuộc chương **Vòng đời dữ liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục và tìm kiếm toàn văn trên document, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Quản lý vòng đời dữ liệu giúp vận hành index và data stream theo quy mô tăng trưởng thực tế.

Sau bài học, bạn có thể phân biệt DSL với ILM, xác định tính năng phù hợp cho Elastic Stack và Serverless, cấu hình retention cho data stream mới hoặc đang tồn tại, theo dõi lifecycle và lập kế hoạch chuyển từ ILM sang DSL.

## 2. Data Stream Lifecycle là gì?

Data Stream Lifecycle là cơ chế tự động quản lý các backing index của data stream theo chính sách vòng đời được cấu hình ở cấp data stream.

Data stream là một tài nguyên logic đại diện cho nhiều backing index. Ứng dụng gửi document vào tên data stream, Elasticsearch ghi document vào write backing index hiện tại. Khi backing index rollover, một backing index mới trở thành write index và các backing index cũ tiếp tục phục vụ truy vấn.

DSL có thể thực hiện các công việc chính:

- **Automatic rollover**: tạo write backing index mới khi điều kiện rollover được đáp ứng.
- **Tail merge**: tối ưu phần đuôi các segment nhỏ sau khi một backing index không còn là write index.
- **Downsampling**: giảm độ chi tiết của dữ liệu time series cũ bằng cách tổng hợp theo khoảng thời gian lớn hơn.
- **Retention**: xóa backing index khi dữ liệu đã vượt thời gian lưu trữ hiệu lực.
- **Frozen transition**: ở các phiên bản Stack hỗ trợ, chuyển backing index cũ sang searchable snapshot trên frozen tier trước khi hết retention.

DSL được cấu hình trên data stream. Các thao tác vòng đời được thực hiện nền theo chu kỳ, không diễn ra đồng bộ với mỗi request index document.

## 3. Data stream và backing index

Một data stream thường có tên như `logs-app-prod`, còn backing index có tên nội bộ dạng:

```text
.ds-logs-app-prod-2026.11.29-000001
.ds-logs-app-prod-2026.11.30-000002
.ds-logs-app-prod-2026.12.01-000003
```

Ứng dụng gửi dữ liệu tới data stream:

```http
POST /logs-app-prod/_doc
{
  "@timestamp": "2026-11-29T10:15:00Z",
  "message": "User signed in",
  "service": "identity"
}
```

Elasticsearch tự định tuyến document đến write backing index hiện tại. Khi rollover, write index đổi sang generation mới. Truy vấn trên tên data stream tìm dữ liệu ở các backing index mà data stream quản lý.

Data stream phù hợp với dữ liệu append-only có trường timestamp, ví dụ:

- Log ứng dụng và audit event.
- Metrics máy chủ, container hoặc thiết bị.
- Telemetry và sự kiện bảo mật.
- Event nghiệp vụ được ghi liên tục theo thời gian.

Data stream yêu cầu trường timestamp được khai báo trong data stream template, mặc định là `@timestamp`. Index request tới data stream phải dùng thao tác tạo document (`op_type=create`); data stream không hỗ trợ cập nhật document hiện có như một index thông thường. Khi cần sửa dữ liệu, phải cân nhắc API và mô hình dữ liệu phù hợp với data stream.

## 4. Phạm vi hỗ trợ theo kiểu triển khai

Điểm khác biệt quan trọng giữa DSL và ILM là khả năng sử dụng trên Elasticsearch Serverless.

| Kiểu triển khai | Data Stream Lifecycle | Index Lifecycle Management |
|---|---|---|
| Self-managed Elastic Stack | Có | Có |
| Elastic Cloud Hosted (versioned Stack) | Có | Có |
| Elastic Cloud on Kubernetes / ECK (versioned Stack) | Có | Có |
| Elasticsearch Serverless | Có | Không |
| Index độc lập, không thuộc data stream | Không | Có trên versioned Stack |

Tài liệu Elastic hiện hành xác nhận DSL hỗ trợ mọi kiểu triển khai của versioned Elastic Stack và Elasticsearch Serverless. DSL chỉ áp dụng cho data stream, không áp dụng trực tiếp cho index độc lập.

ILM không khả dụng trên Elasticsearch Serverless. Trong Serverless, nền tảng tối ưu hiệu năng và hạ tầng thay cho các thao tác chuyển index giữa các data tier do người dùng quản lý. DSL là lựa chọn quản lý retention và một số thao tác tối ưu data stream.

Với Elastic Cloud Hosted, không nên nhầm đây là Serverless. Hosted chạy versioned Elastic Stack, nên có thể sử dụng cả DSL và ILM theo phiên bản, cấu hình và subscription của deployment.

## 5. DSL và ILM khác nhau ở đâu?

| Tiêu chí | Data Stream Lifecycle | Index Lifecycle Management |
|---|---|---|
| Đối tượng | Chỉ data stream và backing indices của nó | Index độc lập và data stream backing indices |
| Mục tiêu | Tự động rollover, tối ưu lưu trữ, downsample và retention | Quản lý chi tiết vòng đời index theo phase và data tier |
| Cấu hình | Ở cấp data stream hoặc index template | ILM policy gắn vào index/template |
| Data tiers | Không có mô hình phase hot/warm/cold tổng quát như ILM | Có hot, warm, cold, frozen, delete |
| Retention | Giữ tối thiểu một khoảng thời gian; xóa sau đó | Có thể xóa theo tuổi index/phase và policy |
| Serverless | Có | Không |
| Index độc lập | Không | Có |
| Tính linh hoạt | Đơn giản hơn, tập trung data stream | Nhiều action và khả năng điều khiển hơn |

DSL phù hợp khi nhu cầu chính là tự động rollover, giữ dữ liệu ít nhất N ngày và tối ưu data stream. ILM phù hợp khi cần quản lý index riêng lẻ hoặc chuyển dữ liệu qua các tier theo yêu cầu lưu trữ và hiệu năng cụ thể.

Không nên chọn DSL chỉ vì nó mới hơn. Hãy bắt đầu từ đối tượng dữ liệu, deployment và yêu cầu lưu trữ. Một cluster có cả index độc lập lẫn data stream có thể dùng ILM cho index độc lập và DSL hoặc ILM cho từng data stream tùy kiến trúc.

## 6. Chu kỳ hoạt động của DSL

DSL kiểm tra các data stream theo chu kỳ cấu hình bởi `data_streams.lifecycle.poll_interval`, mặc định hiện tại là `5m`.

Một lần chạy lifecycle có thể thực hiện các bước chính:

1. Kiểm tra data stream có lifecycle được bật hay không.
2. Rollover write backing index nếu điều kiện rollover được đáp ứng.
3. Tail merge các segment nhỏ trên backing index đã trở thành index cũ.
4. Thực hiện các vòng downsampling nếu được cấu hình và đủ điều kiện.
5. Trên versioned Stack từ 9.5, chuyển backing index đủ điều kiện sang partially mounted searchable snapshot nếu có cấu hình frozen.
6. Áp dụng retention và xóa backing index đã vượt thời gian lưu trữ hiệu lực.

Các bước áp dụng cho backing index do DSL quản lý. Nếu backing index đang được ILM quản lý, DSL bỏ qua các thao tác vòng đời tương ứng trên backing index đó.

```mermaid
flowchart TD
    A["Data stream lifecycle poll"] --> B["Kiểm tra stream và backing indices"]
    B --> C["Rollover write index nếu đủ điều kiện"]
    C --> D["Tail merge backing index cũ"]
    D --> E["Downsample nếu được cấu hình"]
    E --> F["Frozen searchable snapshot nếu Stack hỗ trợ"]
    F --> G["Áp dụng effective retention"]
    G --> H["Xóa backing index quá hạn"]
```

Rollover và xóa index là các thao tác nền. Thời điểm một backing index thực sự bị xóa có thể muộn hơn thời điểm đạt retention vì DSL chạy theo chu kỳ và cần bảo đảm dữ liệu đã được lưu đủ thời gian.

## 7. Retention là thời gian lưu tối thiểu

Một điểm dễ hiểu nhầm: `data_retention: "30d"` không có nghĩa Elasticsearch sẽ xóa document chính xác vào giây thứ 30 ngày.

Retention là khoảng thời gian tối thiểu dữ liệu phải được giữ. Sau khi khoảng thời gian đó trôi qua, Elasticsearch **được phép** xóa backing index trong một lần lifecycle chạy phù hợp.

DSL sử dụng `generation_time` của backing index đã rollover để tính retention, không đơn giản lấy thời điểm index được tạo. Điều này giúp bảo đảm mọi document trong backing index đã vượt thời gian lưu tối thiểu trước khi cả index bị xóa.

Ví dụ:

- Data stream có retention 30 ngày.
- Một backing index rollover vào ngày 1.
- Lifecycle không xóa nó trước khi generation time vượt 30 ngày.
- Sau khi đủ điều kiện, index được xóa ở một lần lifecycle chạy sau đó.

Vì vậy, retention là cam kết lưu tối thiểu, không phải lịch xóa chính xác. Không dùng thời điểm xóa thực tế làm căn cứ duy nhất để bảo đảm yêu cầu pháp lý; hãy thiết kế khoảng an toàn và theo dõi lifecycle.

## 8. Bốn khái niệm retention

DSL tính thời gian lưu hiệu lực dựa trên các cấu hình sau:

| Khái niệm | Cấu hình | Ý nghĩa |
|---|---|---|
| Data stream retention | `data_retention` | Retention cấu hình riêng trên một data stream. |
| Global default retention | `data_streams.lifecycle.retention.default` | Retention áp dụng cho data stream được DSL quản lý nhưng chưa đặt retention riêng. |
| Global max retention | `data_streams.lifecycle.retention.max` | Giới hạn trên, ghi đè retention dài hơn được cấu hình riêng. |
| Effective retention | `effective_retention` | Thời gian lưu thực tế được tính từ các cấu hình trên. |

Nếu không có retention riêng và không có global default, dữ liệu được giữ vô thời hạn. Nếu có global default, data stream không khai báo retention riêng sẽ nhận giá trị mặc định đó.

Nếu data stream đặt retention dài hơn global max, global max giới hạn retention hiệu lực. Global default và global max giúp quản trị viên áp dụng chuẩn lưu trữ nhất quán trên cluster.

Các global retention này không áp dụng cho data stream nội bộ của Elastic (system data stream hoặc data stream có tên bắt đầu bằng dấu chấm).

## 9. Tạo data stream mới có lifecycle bằng index template

Để data stream mới nhận lifecycle, khai báo lifecycle trong index template khớp với tên data stream.

Ví dụ tạo template cho log ứng dụng:

```http
PUT /_index_template/logs-app-template
{
  "index_patterns": ["logs-app-*"],
  "data_stream": {},
  "priority": 501,
  "template": {
    "lifecycle": {
      "data_retention": "30d"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "match_only_text"
        },
        "service": {
          "type": "keyword"
        },
        "level": {
          "type": "keyword"
        }
      }
    }
  },
  "_meta": {
    "description": "Application logs with 30-day data stream retention"
  }
}
```

Giải thích:

- `index_patterns`: tên data stream sẽ khớp template.
- `data_stream: {}`: đánh dấu template dành cho data stream.
- `priority`: độ ưu tiên template; ví dụ dùng 501 để tránh đụng built-in template có priority thấp hơn.
- `template.lifecycle.data_retention`: thời gian lưu tối thiểu.
- `template.mappings`: mapping dùng cho backing indices.

Tạo data stream bằng cách index document vào tên stream:

```http
POST /logs-app-prod/_doc
{
  "@timestamp": "2026-11-29T10:15:00Z",
  "message": "User signed in",
  "service": "identity",
  "level": "info"
}
```

Nếu chưa có data stream, Elasticsearch tạo nó dựa trên index template phù hợp. Document phải có timestamp hợp lệ. Với data stream, thao tác ghi là create; không gửi update request như với index thông thường.

Kiểm tra data stream:

```http
GET /_data_stream/logs-app-prod
```

Kiểm tra lifecycle:

```http
GET /_data_stream/logs-app-prod/_lifecycle
```

Kết quả cần cho biết lifecycle được bật và retention hiệu lực phù hợp với template.

## 10. Cấu hình lifecycle cho data stream đang tồn tại

Với data stream đã được tạo, cập nhật lifecycle bằng API:

```http
PUT /_data_stream/logs-app-prod/_lifecycle
{
  "data_retention": "60d"
}
```

Thay đổi được áp dụng ở cấp data stream và ảnh hưởng tới các backing index thuộc stream theo quy tắc lifecycle. Không cần sửa từng backing index riêng lẻ.

Để tắt DSL:

```http
PUT /_data_stream/logs-app-prod/_lifecycle
{
  "enabled": false
}
```

Khi `enabled: false`, DSL không thực hiện quản lý vòng đời cho data stream đó. Nếu backing indices có ILM policy, ILM có thể trở thành cơ chế quản lý tiếp theo tùy cấu hình `prefer_ilm`.

Không nhầm việc tắt retention với việc xóa data stream. Tắt lifecycle chỉ dừng hoạt động của DSL; dữ liệu vẫn còn trong backing indices cho đến khi một thao tác khác quản lý hoặc xóa chúng.

## 11. Cấu hình retention mặc định và tối đa ở cấp cluster

Quản trị viên có thể đặt retention mặc định và giới hạn tối đa:

```http
PUT /_cluster/settings
{
  "persistent": {
    "data_streams.lifecycle.retention.default": "7d",
    "data_streams.lifecycle.retention.max": "90d"
  }
}
```

Ý nghĩa:

- Data stream không đặt retention riêng sẽ có effective retention mặc định 7 ngày.
- Data stream đặt retention 365 ngày sẽ bị giới hạn ở mức tối đa 90 ngày.
- Data stream đặt retention 30 ngày vẫn dùng 30 ngày vì nằm trong giới hạn.

Giá trị `data_streams.lifecycle.retention.max` phải lớn hơn 10 giây. Giá trị default phải lớn hơn 10 giây và nhỏ hơn hoặc bằng max. Hãy kiểm tra giới hạn và cấu hình của phiên bản đang chạy trước khi áp dụng thay đổi cluster-wide.

Dùng persistent settings để cấu hình còn hiệu lực sau restart. Nếu muốn thử nghiệm tạm thời, có thể dùng transient settings nhưng cần hiểu thứ tự ưu tiên giữa transient và persistent.

Không đặt global max thấp hơn yêu cầu tuân thủ dữ liệu của bất kỳ data stream nào. Thay đổi này có thể cho phép Elasticsearch xóa dữ liệu sớm hơn retention mà ứng dụng đã cấu hình riêng.

## 12. Kiểm tra retention hiệu lực

Đọc cấu hình lifecycle của data stream:

```http
GET /_data_stream/logs-app-prod/_lifecycle
```

Response có thể chứa:

```json
{
  "data_streams": [
    {
      "name": "logs-app-prod",
      "lifecycle": {
        "enabled": true,
        "data_retention": "30d",
        "effective_retention": "30d",
        "retention_determined_by": "data_stream_configuration"
      }
    }
  ],
  "global_retention": {
    "default_retention": "7d",
    "max_retention": "90d"
  }
}
```

Các trường quan trọng:

- `enabled`: lifecycle có đang bật không.
- `data_retention`: retention riêng của data stream.
- `effective_retention`: retention thực tế được áp dụng.
- `retention_determined_by`: cấu hình nào quyết định effective retention.
- `global_retention`: các giới hạn mặc định và tối đa ở cấp cluster.

Ví dụ response chỉ để minh họa. Giá trị thật phụ thuộc template, lifecycle API và cluster settings.

## 13. Explain lifecycle của backing indices

Dùng Explain API để kiểm tra trạng thái của các backing indices:

```http
GET /logs-app-prod/_lifecycle/explain
```

API giúp xác định:

- Backing index có được DSL quản lý không.
- Lifecycle nào đang áp dụng.
- Retention hiệu lực.
- Thời gian từ lúc index được tạo hoặc rollover.
- Thông tin phục vụ chẩn đoán vì sao một backing index chưa đủ điều kiện xóa.

Khi data stream có cả backing index do ILM và DSL quản lý trong giai đoạn chuyển đổi, Explain giúp kiểm tra từng index thay vì chỉ nhìn cấu hình tổng thể của data stream.

Có thể kiểm tra thống kê lifecycle:

```http
GET /_lifecycle/stats
```

API stats hỗ trợ quan sát hoạt động của lifecycle trên cluster. Kết hợp với data stream API, Explain API và cluster health để tìm nguyên nhân rollover hoặc retention chưa chạy như dự kiến.

## 14. Downsampling trong Data Stream Lifecycle

Downsampling giảm độ chi tiết của dữ liệu time series bằng cách gom nhiều điểm đo thành các bucket thời gian lớn hơn và lưu giá trị tổng hợp.

Ví dụ dữ liệu metric được ghi mỗi 10 giây. Khi dữ liệu đã cũ, ứng dụng có thể chỉ cần trung bình, min, max hoặc tổng hợp theo từng 5 phút hoặc 1 giờ thay vì từng 10 giây.

Downsampling chỉ áp dụng cho time series data stream. Data stream cần có mapping và index mode phù hợp với time series; không áp dụng tùy tiện cho log hoặc document thông thường.

Ví dụ cấu hình hai vòng downsampling:

```http
PUT /_data_stream/metrics-host-prod/_lifecycle
{
  "data_retention": "90d",
  "downsampling_method": "aggregate",
  "downsampling": [
    {
      "after": "1d",
      "fixed_interval": "10m"
    },
    {
      "after": "7d",
      "fixed_interval": "1h"
    }
  ]
}
```

Ý nghĩa:

- Sau khi backing index rollover và đủ điều kiện, vòng đầu tổng hợp dữ liệu theo 10 phút.
- Vòng tiếp theo tổng hợp dữ liệu theo 1 giờ khi đã đủ thời gian kể từ rollover.
- Retention 90 ngày vẫn là thời gian lưu tối thiểu cho dữ liệu của data stream.

Downsampling chỉ chạy sau khi index đã rollover và time series end time của index đã qua. Dữ liệu đang ghi vào write index không được downsample.

Chọn `fixed_interval` dựa trên tần suất đo và nhu cầu phân tích. Khoảng càng lớn càng giảm số điểm dữ liệu nhưng càng mất chi tiết. Hãy kiểm tra các aggregation cần dùng sau downsampling trước khi triển khai.

## 15. Downsampling method và giới hạn theo phiên bản

Data Stream Lifecycle hỗ trợ phương thức downsampling theo cấu hình của phiên bản:

- `aggregate`: lưu các thống kê tổng hợp, giữ nhiều thông tin hơn.
- `last_value`: giữ giá trị mới nhất trong bucket, giảm dung lượng mạnh hơn nhưng mất thông tin thống kê của các giá trị trước.

Không mặc định mọi phiên bản hỗ trợ mọi method ở cùng trạng thái. Tài liệu Elastic hiện hành đánh dấu một số phương thức là preview từ Stack 9.3 hoặc Serverless preview; hãy kiểm tra trạng thái feature theo deployment trước khi sử dụng.

Downsampling cần dữ liệu đã read-only và cấu hình time series hợp lệ. Hãy kiểm thử các truy vấn dashboard, alert và aggregation trên dữ liệu đã downsample để xác nhận ứng dụng vẫn đọc được kết quả như mong đợi.

Từ Stack 9.5 và Serverless, DSL có giới hạn số backing index của mỗi data stream được submit downsampling đồng thời bằng setting `data_streams.lifecycle.downsampling.max_indices_in_progress`, mặc định 10. Giới hạn này giúp tránh nhiều index lịch sử cùng downsample gây quá tải cluster.

## 16. Frozen transition và searchable snapshots

Từ versioned Elastic Stack 9.5, DSL có thể chuyển backing index cũ sang partially mounted searchable snapshot trên frozen tier bằng cấu hình `frozen_after`.

Ví dụ:

```http
PUT /_data_stream/logs-app-prod/_lifecycle
{
  "data_retention": "365d",
  "frozen_after": "30d"
}
```

Điều kiện:

- `frozen_after` phải ngắn hơn `data_retention` nếu cả hai cùng được khai báo.
- Cần default snapshot repository phù hợp.
- Cần license/subscription cho searchable snapshots theo deployment.
- Tính năng này được hỗ trợ trên Stack 9.5+; Serverless không hỗ trợ frozen transition của DSL.

Frozen transition giúp giảm local storage cho dữ liệu cũ nhưng vẫn giữ khả năng tìm kiếm qua searchable snapshots. Nó không phải bản sao lưu thay thế cho snapshot strategy; vẫn cần thiết kế backup, retention và khôi phục riêng.

## 17. Global minimum lifecycle

Trên các phiên bản có setting này, `data_streams.lifecycle.minimum.enabled` mặc định là `true`. Minimum lifecycle giúp quản lý một số thao tác cần thiết để time series data stream duy trì sức khỏe ngay cả khi stream chưa khai báo lifecycle riêng.

Minimum lifecycle chỉ thực hiện các thao tác nền như rollover và tail merge. Nó không downsample hoặc xóa dữ liệu, kể cả khi cluster có cấu hình global retention.

Nếu backing index có ILM policy, ILM tiếp tục quản lý theo mặc định khi `index.lifecycle.prefer_ilm: true`. Muốn DSL quản lý backing index trong trường hợp cả hai cơ chế cùng được cấu hình, cần kiểm tra và đặt `prefer_ilm: false` theo đúng quy trình.

Không nhầm minimum lifecycle với retention policy. Việc một data stream được tự động rollover không có nghĩa dữ liệu của nó sẽ tự động bị xóa sau một số ngày.

## 18. Khi ILM và DSL cùng được cấu hình

Một data stream có thể có ILM policy trên backing index và đồng thời có data stream lifecycle. Tuy nhiên, một backing index tại một thời điểm chỉ do một hệ thống quản lý.

Setting `index.lifecycle.prefer_ilm` quyết định cơ chế ưu tiên khi cả ILM và DSL cùng có khả năng quản lý backing index:

| `index.lifecycle.prefer_ilm` | Hệ thống quản lý backing index |
|---|---|
| `true` | ILM được ưu tiên nếu index có ILM policy. |
| `false` | DSL được ưu tiên khi data stream có lifecycle. |

Mặc định hiện tại là `true`. Vì vậy, chỉ thêm lifecycle vào data stream chưa chắc đã chuyển các backing index đang được ILM quản lý sang DSL.

Có thể kiểm tra trạng thái bằng:

```http
GET /_data_stream/logs-app-prod
```

Response mô tả từng backing index, gồm:

- `managed_by`: hệ thống đang quản lý backing index.
- `ilm_policy`: policy ILM gắn với backing index nếu có.
- `prefer_ilm`: giá trị ưu tiên ILM.
- `next_generation_managed_by`: hệ thống dự kiến quản lý backing index tiếp theo.

Đây là API quan trọng khi vận hành data stream trong giai đoạn chuyển đổi.

## 19. Chuyển data stream từ ILM sang DSL

Quá trình chuyển đổi thường diễn ra dần theo generation, không thay đổi cơ chế quản lý của toàn bộ backing indices cũ ngay lập tức.

Giả sử data stream hiện có hai backing index do ILM quản lý. Để backing index mới dùng DSL:

1. Cập nhật index template để đặt `index.lifecycle.prefer_ilm: false` cho backing index mới.
2. Thêm lifecycle cấu hình vào template cho data stream mới.
3. Cập nhật lifecycle cho data stream hiện tại bằng lifecycle API.
4. Rollover data stream để tạo write backing index mới.
5. Kiểm tra `managed_by` của từng backing index.

Ví dụ cập nhật template:

```http
PUT /_index_template/logs-app-template
{
  "index_patterns": ["logs-app-*"],
  "data_stream": {},
  "priority": 501,
  "template": {
    "settings": {
      "index.lifecycle.name": "logs-app-ilm-policy",
      "index.lifecycle.prefer_ilm": false
    },
    "lifecycle": {
      "data_retention": "30d"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "match_only_text"
        }
      }
    }
  }
}
```

Trong ví dụ này, `logs-app-ilm-policy` là policy ILM đã tồn tại trên data stream trước khi chuyển đổi. Giữ tham chiếu policy trong template nếu cần để các backing index cũ tiếp tục hoàn tất ILM và để có đường quay lại ILM; chỉ đặt `prefer_ilm: false` để DSL quản lý generation mới. Nếu hệ thống không có ILM policy hiện hữu, bỏ setting `index.lifecycle.name` và chỉ cấu hình lifecycle DSL.

Template chỉ áp dụng cho backing index được tạo sau khi template thay đổi. Nó không tự thay đổi lifecycle của data stream đã tồn tại.

Cập nhật data stream hiện tại:

```http
PUT /_data_stream/logs-app-prod/_lifecycle
{
  "data_retention": "30d"
}
```

Rollover để tạo generation mới:

```http
POST /logs-app-prod/_rollover
```

Kiểm tra lại:

```http
GET /_data_stream/logs-app-prod
```

Backing index cũ tiếp tục do ILM quản lý cho đến khi chúng hoàn thành policy và được xóa. Backing index mới có thể được DSL quản lý vì template đặt `prefer_ilm: false`. Một data stream vì vậy có thể tạm thời chứa backing indices được quản lý bởi hai hệ thống khác nhau.

Không xóa ILM policy cũ khi vẫn còn backing index phụ thuộc vào nó. Hãy chờ các index cũ hoàn tất, xác minh trạng thái và chỉ dọn policy sau khi không còn đối tượng sử dụng.

## 20. Quay lại ILM hoặc tắt DSL

Nếu cần quay lại ILM, cần bảo đảm template và data stream được cấu hình nhất quán:

- Giữ ILM policy và gắn policy cho backing index mới.
- Đặt `index.lifecycle.prefer_ilm: true` cho generation mới.
- Tắt hoặc xóa lifecycle DSL trên data stream.
- Rollover nếu cần tạo backing index mới theo cấu hình ILM.
- Kiểm tra `next_generation_managed_by` và `managed_by`.

Ví dụ tắt DSL:

```http
PUT /_data_stream/logs-app-prod/_lifecycle
{
  "enabled": false
}
```

Nếu template vẫn gắn ILM policy và `prefer_ilm` cho phép ILM quản lý, backing index tiếp theo có thể quay lại ILM. Nếu không có ILM policy phù hợp, backing index mới có thể ở trạng thái unmanaged.

Không xóa policy hoặc template trước khi xác nhận backing index hiện có và generation tiếp theo được quản lý như dự kiến.

## 21. Phạm vi áp dụng trong Serverless

Elasticsearch Serverless có DSL nhưng không có ILM. Điều này thay đổi cách thiết kế:

- Dùng data stream cho log, metric và event theo thời gian.
- Dùng lifecycle retention ở cấp data stream hoặc project settings theo tính năng Serverless được cung cấp.
- Không xây dựng quy trình dựa trên chuyển hot/warm/cold tier bằng ILM.
- Không dùng `_ilm/policy` hoặc ILM explain API như thể Serverless hỗ trợ ILM.
- Không cấu hình frozen transition của DSL trên Serverless; tài liệu hiện hành đánh dấu khả năng này không khả dụng.
- Kiểm tra project feature tier và danh sách settings/API được hỗ trợ vì Serverless chỉ cho phép một tập con cấu hình Elasticsearch.

Với Serverless, Kibana Streams/Index Management có thể là giao diện thuận tiện để chỉnh retention. API data stream lifecycle cũng có thể dùng cho các thao tác được deployment hỗ trợ.

Không suy luận khả năng của Serverless từ một cluster Elastic Cloud Hosted có cùng phiên bản số. Đây là hai kiểu triển khai khác nhau với phạm vi API và quản lý hạ tầng khác nhau.

## 22. Quyền truy cập cần thiết

Để cập nhật lifecycle cho một data stream, người vận hành cần quyền index `manage_data_stream_lifecycle` trên data stream và các backing indices liên quan.

Ngoài ra:

- Đọc trạng thái data stream cần quyền đọc/monitor phù hợp.
- Cấu hình global retention cần quyền quản lý cluster settings.
- Thực hiện rollover cần quyền quản lý data stream tương ứng.
- Cấu hình searchable snapshots cần quyền và license phù hợp cho snapshot repository.
- Truy cập Streams UI cần quyền Kibana tương ứng với tính năng được bật.

Hãy cấp quyền tối thiểu theo vai trò. Ứng dụng ingest thông thường không cần quyền thay đổi lifecycle hoặc cluster retention.

## 23. Best practices

- **Dùng data stream cho dữ liệu append-only có timestamp**: log, metric, event và telemetry là các trường hợp phù hợp.
- **Chọn retention theo yêu cầu nghiệp vụ**: phân biệt thời gian phải giữ với thời điểm dữ liệu có thể bị xóa.
- **Đặt global max có chủ đích**: tránh vô tình xóa dữ liệu sớm hơn cam kết pháp lý hoặc SLA.
- **Theo dõi effective retention**: không chỉ đọc giá trị `data_retention` riêng lẻ.
- **Kiểm tra hệ thống quản lý backing index**: dùng `managed_by` và `next_generation_managed_by` khi có cả ILM và DSL.
- **Đo rollover và downsampling**: chọn chu kỳ theo tốc độ ingest, kích thước shard và độ chi tiết cần cho dashboard.
- **Giữ snapshot độc lập với lifecycle**: retention hoặc frozen transition không thay thế backup.
- **Kiểm thử trên staging**: đặc biệt khi đổi từ ILM sang DSL hoặc đổi retention toàn cluster.
- **Đọc tài liệu đúng deployment**: Serverless, Hosted và self-managed có thể khác nhau về API và tính năng.
- **Giữ lại bằng chứng vận hành**: lưu cấu hình, thời điểm thay đổi và kết quả Explain API để hỗ trợ audit.

## 24. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không cấu hình được DSL cho index độc lập | DSL chỉ áp dụng cho data stream. | Dùng ILM cho index riêng trên versioned Stack hoặc chuyển mô hình dữ liệu sang data stream nếu phù hợp. |
| ILM API không khả dụng trên Serverless | Serverless không hỗ trợ ILM. | Dùng Data Stream Lifecycle và tính năng lifecycle được Serverless hỗ trợ. |
| Data stream có lifecycle nhưng backing index vẫn do ILM quản lý | `prefer_ilm` mặc định true và backing index có ILM policy. | Kiểm tra template và `index.lifecycle.prefer_ilm`; chuyển đổi theo generation. |
| Retention 30 ngày nhưng index chưa bị xóa | Retention là thời gian lưu tối thiểu, lifecycle chạy theo chu kỳ và dùng generation time. | Kiểm tra effective retention, rollover time và Explain API. |
| Data stream không có retention như mong đợi | Global default/max hoặc template khác đang quyết định giá trị. | Đọc lifecycle API và global settings. |
| Global max không được chấp nhận | Giá trị không hợp lệ hoặc nhỏ hơn giới hạn tối thiểu. | Kiểm tra yêu cầu lớn hơn 10 giây và default không vượt max. |
| Downsampling không chạy | Stream không phải time series, index chưa rollover hoặc time series end time chưa qua. | Kiểm tra index mode, rollover và timestamp range. |
| Frozen transition không chạy trên Serverless | Frozen transition DSL không khả dụng trên Serverless. | Dùng lifecycle options có hỗ trợ trên Serverless. |
| Backing index mới chuyển về ILM | Template vẫn gắn ILM policy và `prefer_ilm` là true. | Cập nhật template và kiểm tra generation tiếp theo. |
| Backing index mới unmanaged | Không có ILM policy fallback và DSL bị tắt hoặc không áp dụng. | Kiểm tra template, lifecycle enabled và `next_generation_managed_by`. |
| Không cập nhật được lifecycle | Thiếu `manage_data_stream_lifecycle` hoặc quyền backing index. | Cấp đúng index privilege cho tài khoản vận hành. |

## 25. Bài tập thực hành

**Bài 1 — Phạm vi.** Có thể áp dụng Data Stream Lifecycle trực tiếp cho index `orders-2026` không thuộc data stream không?

*Đáp án:* Không. DSL chỉ quản lý data stream. Dùng ILM cho index độc lập trên versioned Elastic Stack nếu phù hợp.

**Bài 2 — Deployment.** Một dự án chạy Elasticsearch Serverless cần tự động giữ log 30 ngày. Nên dùng cơ chế nào?

*Đáp án:* Data Stream Lifecycle. ILM không khả dụng trên Serverless.

**Bài 3 — Retention.** `data_retention: "30d"` có nghĩa document bị xóa đúng 30 ngày sau khi ghi không?

*Đáp án:* Không. Đây là thời gian lưu tối thiểu. DSL áp dụng retention trên backing index đã rollover dựa trên generation time và xóa ở một lần lifecycle chạy sau đó.

**Bài 4 — Global maximum.** Data stream đặt 365 ngày nhưng cluster đặt `retention.max=90d`. Effective retention tối đa là bao nhiêu?

*Đáp án:* 90 ngày, vì global max giới hạn retention dài hơn được cấu hình riêng.

**Bài 5 — Global default.** Data stream không khai báo retention riêng, cluster đặt default 7 ngày và max 90 ngày. Retention nào được áp dụng?

*Đáp án:* 7 ngày, nếu data stream được DSL quản lý và không có cấu hình khác quyết định effective retention.

**Bài 6 — Coexistence.** Vì sao backing index vẫn do ILM quản lý sau khi thêm lifecycle DSL vào data stream?

*Đáp án:* `index.lifecycle.prefer_ilm` mặc định true. Khi index có ILM policy và cả hai cơ chế cùng được cấu hình, ILM được ưu tiên.

**Bài 7 — Migration.** Khi chuyển từ ILM sang DSL, các backing index cũ có tự chuyển sang DSL ngay không?

*Đáp án:* Không. Các backing index đã được ILM quản lý tiếp tục do ILM xử lý; backing index generation mới có thể do DSL quản lý sau khi template và lifecycle được cấu hình đúng.

**Bài 8 — Downsampling.** Có thể downsample một index log thông thường không?

*Đáp án:* Không bằng data stream lifecycle downsampling. Downsampling áp dụng cho time series data stream có cấu hình phù hợp.

**Bài 9 — Frozen.** Một dự án Serverless muốn dùng `frozen_after` của DSL. Có thể làm không?

*Đáp án:* Không. Frozen transition của DSL hiện yêu cầu versioned Elastic Stack 9.5+ và không khả dụng trên Serverless.

**Bài 10 — Chẩn đoán.** API nào cho biết backing index đang được quản lý bởi ILM, DSL hay chưa được quản lý?

*Đáp án:* `GET /_data_stream/<name>`, xem `managed_by`, `prefer_ilm` và `next_generation_managed_by`; kết hợp Explain lifecycle để kiểm tra chi tiết.

## 26. Tài liệu tham khảo

- [Elastic — Data stream lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream): phạm vi hỗ trợ, cách hoạt động, rollover, tail merge, downsampling, frozen transition và retention.
- [Elastic — Data lifecycle](https://www.elastic.co/docs/manage-data/lifecycle): so sánh Data Stream Lifecycle với Index Lifecycle Management và giới hạn Serverless.
- [Elastic — Setting retention for data streams](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/tutorial-data-stream-retention): data retention, global default, global max và effective retention.
- [Elastic — Create a data stream with a lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/tutorial-create-data-stream-with-lifecycle): cấu hình lifecycle trong index template và xác minh.
- [Elastic — Update the lifecycle of a data stream](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/tutorial-update-existing-data-stream): cập nhật lifecycle của data stream hiện có.
- [Elastic — Data stream lifecycle settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/data-stream-lifecycle-settings): cluster settings, polling, rollover và ưu tiên ILM.
- [Elastic — Migrate ILM-managed data streams to data stream lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/tutorial-migrate-ilm-managed-data-stream-to-data-stream-lifecycle): chuyển đổi dần theo backing index generation.
- [Elastic — Downsampling a time series data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/run-downsampling): downsampling với DSL và ILM.
- [Elastic — Get data streams API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-get-data-stream): kiểm tra backing indices, managed_by và prefer_ilm.

**Ghi nhớ:** Data Stream Lifecycle là cơ chế vòng đời đơn giản cho data stream, hỗ trợ versioned Elastic Stack và Elasticsearch Serverless; nó không quản lý index độc lập. ILM có thể quản lý index và data stream trên versioned Stack nhưng không có trên Serverless. Retention là thời gian lưu tối thiểu; hãy kiểm tra effective retention, deployment, `prefer_ilm` và trạng thái từng backing index trước khi thay đổi chính sách.

