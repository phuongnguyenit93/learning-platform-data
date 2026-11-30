# Audit logging và truy vết truy cập dữ liệu

Trong một hệ thống Elasticsearch dùng chung, việc xác định ai đã truy cập dữ liệu, request nào được thực thi, request bị từ chối vì lý do gì và thay đổi bảo mật diễn ra lúc nào là yêu cầu quan trọng của vận hành. Khi có sự cố, đội ngũ cần nối được danh tính ở tầng ứng dụng với hành động Elasticsearch đã nhận và kết quả kiểm tra quyền.

Elasticsearch cung cấp audit logging để ghi lại các sự kiện liên quan đến xác thực, cấp quyền, từ chối truy cập và thay đổi cấu hình bảo mật. Audit log giúp trả lời các câu hỏi như người dùng nào gọi API, request hướng đến index nào, hành động được cho phép hay bị từ chối và request xuất phát từ node hoặc địa chỉ nào. Để truy vết hoàn chỉnh, cần kết hợp audit log với log của API gateway, ứng dụng và hệ thống tập trung log.

Audit logging ghi nhận sự kiện bảo mật ở mức request và hành động. Nó không tự tạo bản sao đầy đủ của response, không đảm bảo lưu lại từng document đã trả về và không thay thế cơ chế phân quyền. Nếu nghiệp vụ cần biết chính xác người dùng cuối đã xem những bản ghi nào, ứng dụng phải bổ sung dấu vết ở tầng nghiệp vụ với chính sách bảo vệ dữ liệu phù hợp.

## 1. Audit logging giải quyết vấn đề gì?

Audit logging tạo dấu vết có cấu trúc về các hoạt động liên quan đến bảo mật. Khi được cấu hình đúng, log có thể hỗ trợ:

- Điều tra truy cập trái phép, credential bị lộ hoặc hành vi bất thường.
- Xác định người dùng, service account hoặc API key đã gọi một hành động trên index nào.
- Phân biệt request được cấp quyền với request bị từ chối.
- Theo dõi xác thực thành công/thất bại và các lần sử dụng `run_as`.
- Phát hiện thay đổi security configuration như user, role hoặc role mapping.
- Đối chiếu sự kiện Elasticsearch với request ID, trace ID và log của ứng dụng.
- Cung cấp bằng chứng phục vụ kiểm toán, điều tra sự cố và chính sách lưu trữ.

Audit log có giá trị nhất khi mỗi request dùng một danh tính riêng, đồng hồ các hệ thống được đồng bộ, log được chuyển ra nơi lưu trữ độc lập và sự kiện có thể tìm kiếm theo thời gian, user, action, index và request identifier.

### 1.1. Phân biệt các loại log

| Loại log | Mục đích chính | Câu hỏi thường trả lời |
| --- | --- | --- |
| Audit log | Ghi sự kiện xác thực, phân quyền và hành động bảo mật | Ai đã gọi hành động nào, trên tài nguyên nào, được cho phép hay từ chối? |
| Elasticsearch server log | Ghi hoạt động của node, lỗi runtime và sự kiện vận hành | Node gặp lỗi gì, thành phần nào khởi động hoặc thất bại? |
| Slow log | Ghi truy vấn hoặc indexing chậm theo ngưỡng cấu hình | Query hoặc thao tác nào có thời gian xử lý cao? |
| Deprecation log | Ghi việc sử dụng API hoặc cấu hình đã bị deprecated | Thành phần nào cần sửa trước khi nâng cấp? |
| Application/API gateway log | Ghi người dùng nghiệp vụ, endpoint, tenant và luồng request | Người dùng cuối đã thực hiện thao tác nghiệp vụ nào? |

Slow log không phải audit log: một truy vấn rất nhanh vẫn có thể cần được kiểm toán. Application log cũng không thay thế audit log của Elasticsearch vì request có thể bị từ chối ở tầng Elasticsearch sau khi đã qua gateway.

### 1.2. Phạm vi và giới hạn của audit event

Audit event thường cho biết danh tính được Elasticsearch nhận diện, loại request hoặc hành động, tài nguyên liên quan và kết quả kiểm tra bảo mật. Nội dung chi tiết có thể khác nhau giữa REST request, transport action, event type và phiên bản Elasticsearch.

Không nên diễn giải một sự kiện `access_granted` thành bằng chứng rằng một tập document cụ thể đã được trả về cho client. Sự kiện cho biết hành động được phép theo cơ chế bảo mật tại thời điểm đó; nó không phải nhật ký đầy đủ từng document, từng field hoặc response body. Tương tự, `access_denied` cho biết request bị chặn, nhưng cần kết hợp log ứng dụng và thông tin request để hiểu ý định nghiệp vụ.

Phạm vi audit event, cách ghi và các tùy chọn có thể phụ thuộc phiên bản Elasticsearch, cấu hình và subscription/license. Trước khi triển khai production, kiểm tra tài liệu đúng phiên bản và quyền sử dụng của môi trường đang chạy.

## 2. Các nhóm sự kiện cần theo dõi

Elasticsearch có thể phát ra nhiều nhóm audit event. Các event name dưới đây là những loại thường dùng; danh sách được hỗ trợ và tên chính xác cần được đối chiếu với phiên bản đang vận hành.

| Event | Ý nghĩa | Tình huống điều tra |
| --- | --- | --- |
| `authentication_success` | Xác thực thành công | Xác định danh tính và realm đã xác thực request |
| `authentication_failed` | Xác thực thất bại | Phát hiện credential sai hoặc hoạt động dò mật khẩu |
| `realm_authentication_failed` | Xác thực qua realm thất bại | Điều tra kết nối hoặc cấu hình realm |
| `access_granted` | Hành động được cấp quyền | Theo dõi truy cập thành công ở mức action/request |
| `access_denied` | Hành động bị từ chối | Phát hiện user hoặc service account truy cập sai phạm vi |
| `anonymous_access_denied` | Truy cập anonymous bị từ chối | Phát hiện request không có danh tính hợp lệ |
| `run_as_granted` | Yêu cầu impersonation được chấp thuận | Truy vết actor và danh tính hiệu lực |
| `run_as_denied` | Yêu cầu impersonation bị từ chối | Phát hiện sử dụng `run_as` ngoài phạm vi |
| `security_config_change` | Thay đổi cấu hình bảo mật | Theo dõi thay đổi user, role hoặc role mapping qua API được hỗ trợ |
| `tampered_request` | Request bị phát hiện có dấu hiệu bị sửa đổi | Điều tra request không hợp lệ hoặc bị can thiệp |
| `connection_denied` | Kết nối bị từ chối | Kiểm tra chính sách kết nối hoặc nguồn truy cập |

### 2.1. Vì sao cần cả sự kiện thành công và thất bại?

Chỉ ghi `access_denied` giúp phát hiện lỗi phân quyền, nhưng không thể trả lời ai đã đọc dữ liệu một cách hợp lệ. Với yêu cầu truy vết truy cập dữ liệu, cần cân nhắc `access_granted` cho các hành động cần kiểm toán, cùng các sự kiện xác thực và `run_as` liên quan.

Ghi toàn bộ sự kiện thành công có thể tạo lượng log lớn, đặc biệt với hệ thống search có nhiều request ngắn. Vì vậy, hãy xác định index nhạy cảm, loại service account, hành động cần kiểm toán và yêu cầu lưu giữ trước khi chọn event include. Nếu cần kiểm toán mọi lần truy cập vào một nhóm index, phải kiểm thử rằng cấu hình thực tế ghi đủ event cho các request đại diện.

### 2.2. Theo dõi danh tính và `run_as`

Trong môi trường production, nên dùng user hoặc service account riêng cho từng ứng dụng và chức năng. Khi mọi ứng dụng dùng chung một tài khoản quản trị, audit log không thể phân biệt chính xác nguồn nghiệp vụ của từng request.

Với `run_as`, cần giữ được cả danh tính thực hiện request (actor) và danh tính mà request đang đại diện (effective user). Khi điều tra, không chỉ nhìn tên user cuối cùng; cần xác định ai đã yêu cầu impersonation, quyền `run_as` được cấp từ đâu và danh tính hiệu lực có đúng với phạm vi nghiệp vụ hay không.

API key cũng nên được tạo theo ứng dụng hoặc workload, có quyền tối thiểu và vòng đời quản lý rõ ràng. Nếu event có API key ID hoặc metadata tương ứng, hãy giữ trường này trong hệ thống log tập trung để phân biệt các credential cùng hoạt động dưới một user name.

## 3. Bật audit logging trên Elasticsearch

Audit logging được cấu hình trên từng node trong `elasticsearch.yml`. Một cấu hình minh họa để ghi các sự kiện xác thực, cấp quyền, từ chối truy cập và thay đổi bảo mật:

```yaml
xpack.security.audit.enabled: true

xpack.security.audit.logfile.events.include:
  - authentication_success
  - authentication_failed
  - realm_authentication_failed
  - access_granted
  - access_denied
  - anonymous_access_denied
  - run_as_granted
  - run_as_denied
  - security_config_change
  - tampered_request
  - connection_denied

# Chỉ bật khi đã đánh giá rủi ro dữ liệu trong request body.
xpack.security.audit.logfile.events.emit_request_body: false
```

Đây là cấu hình khởi điểm cần đối chiếu với phiên bản và subscription thực tế. Với hệ thống có lưu lượng cao, có thể chọn nhóm event phù hợp với mục tiêu kiểm toán để kiểm soát dung lượng và chi phí xử lý. Nếu mục tiêu là truy vết các lần đọc dữ liệu được phép, không được vô tình loại `access_granted` khỏi cấu hình.

### 3.1. Áp dụng cấu hình

Các audit setting được cấu hình ở cấp node. Hãy cập nhật cấu hình trên các node cần audit theo quy trình triển khai của cluster, kiểm tra tính tương thích của phiên bản rồi thực hiện restart theo kế hoạch vận hành. Sau khi node khởi động, xác nhận audit logging được bật và event xuất hiện trong file audit tương ứng.

Elasticsearch thường ghi audit event vào file riêng trong thư mục log của node (`path.logs`). Tên file, vị trí thực tế, cơ chế rotation và quyền truy cập phụ thuộc cách cài đặt cùng cấu hình logging. Không giả định file audit nằm ở cùng một đường dẫn trên mọi máy; hãy xác định đường dẫn thực tế của từng node.

### 3.2. Chọn event include có chủ đích

Một cấu hình chỉ ghi event thất bại thường ít log hơn nhưng không đáp ứng yêu cầu theo dõi các lần truy cập được cấp quyền. Một cấu hình ghi toàn bộ event có thể tạo lượng log lớn và gây khó khăn cho việc lưu trữ, tìm kiếm.

Hãy xây dựng ma trận sự kiện theo mục tiêu:

| Mục tiêu | Event nên xem xét |
| --- | --- |
| Phát hiện dò credential | `authentication_failed`, `realm_authentication_failed`, `connection_denied` |
| Theo dõi quyền đọc/ghi index nhạy cảm | `access_granted`, `access_denied` |
| Theo dõi impersonation | `run_as_granted`, `run_as_denied` |
| Theo dõi thay đổi bảo mật | `security_config_change` và event liên quan được phiên bản hỗ trợ |
| Theo dõi request anonymous hoặc bất thường | `anonymous_access_denied`, `tampered_request` |

Sau khi chọn event, kiểm tra thực tế bằng các request kiểm thử có kiểm soát. Không chỉ dựa vào việc setting được chấp nhận khi node khởi động; phải xác nhận event tương ứng được ghi, có đủ trường cần thiết và được chuyển đến hệ thống lưu trữ.

## 4. Nội dung audit event và cách đọc

Audit log thường được ghi theo dạng JSON để có thể phân tích tự động. Tùy event và phiên bản, các trường có thể bao gồm timestamp, node, cluster, event type/action, request, user, origin, indices, authentication realm và opaque ID.

Ví dụ dưới đây là cấu trúc minh họa đã được chuẩn hóa để giải thích các thông tin cần giữ. Tên trường trong raw audit file có thể khác:

```json
{
  "@timestamp": "2026-11-29T10:15:20.123Z",
  "cluster": { "name": "orders-prod" },
  "node": { "name": "es-data-02", "id": "node-id-02" },
  "event": {
    "category": "database",
    "action": "access_granted",
    "outcome": "success"
  },
  "user": {
    "name": "svc-orders-api",
    "roles": ["orders_reader"]
  },
  "source": { "ip": "10.20.4.15" },
  "elasticsearch": {
    "audit": {
      "indices": ["orders-2026.11"],
      "request_method": "POST",
      "request_path": "/orders-*/_search",
      "opaque_id": "orders-api:request-8f2a"
    }
  }
}
```

Khi đọc một event, hãy tìm câu trả lời cho các nhóm thông tin sau:

| Nhóm | Trường cần giữ sau khi parse/normalize | Ý nghĩa |
| --- | --- | --- |
| Thời gian | `@timestamp` hoặc timestamp gốc | Thời điểm node phát event; cần chuẩn hóa timezone |
| Nguồn phát | Cluster, node ID, node name | Xác định node ghi nhận request |
| Hành động | Event type, action, outcome | Request thuộc loại nào và được cho phép hay từ chối |
| Danh tính | User, roles, realm, API key ID nếu có | Ai được Elasticsearch xác thực |
| Nguồn truy cập | Origin/address hoặc source IP | Request đến từ đâu theo góc nhìn của node |
| Tài nguyên | Danh sách index hoặc alias liên quan | Request nhắm đến dữ liệu nào |
| Request correlation | Request ID, opaque ID, trace ID nếu có | Nối event với log của ứng dụng/gateway |
| Impersonation | Actor và effective user nếu có `run_as` | Phân biệt người gọi và danh tính được đại diện |

Không phải event nào cũng có đủ tất cả trường. Pipeline ingest nên giữ raw event để điều tra và tạo thêm các trường chuẩn hóa cho tìm kiếm, dashboard và alert. Không xóa các trường gốc chỉ vì đã ánh xạ sang ECS hoặc schema nội bộ.

## 5. Truy vết request qua nhiều tầng

Một request tìm kiếm thường đi qua ứng dụng, API gateway hoặc reverse proxy rồi mới đến Elasticsearch. Để nối các log này, cần một correlation identifier được tạo ở đầu luồng và truyền xuyên suốt.

### 5.1. Dùng `X-Opaque-Id`

Ứng dụng có thể gửi header `X-Opaque-Id` với giá trị duy nhất cho mỗi request:

```http
POST /orders-*/_search
Authorization: ApiKey <API_KEY>
X-Opaque-Id: orders-api:request-8f2a
Content-Type: application/json

{
  "size": 10,
  "query": {
    "term": {
      "status": "paid"
    }
  }
}
```

`X-Opaque-Id` giúp gắn request Elasticsearch với log ứng dụng hoặc gateway nếu giá trị được ghi ở cả hai nơi. Nên tạo giá trị khó trùng, giới hạn độ dài theo quy ước nội bộ và không đưa thông tin bí mật, token, email hoặc dữ liệu cá nhân vào header.

Với ứng dụng có distributed tracing, có thể duy trì thêm trace ID và span ID theo chuẩn tracing đang dùng. Không giả định trace ID tự động xuất hiện trong mọi audit event; hãy kiểm thử phiên bản và pipeline thực tế. `X-Opaque-Id` và trace ID có thể cùng tồn tại với vai trò khác nhau.

### 5.2. Nối audit log với log ứng dụng

Log ứng dụng nên ghi thông tin nghiệp vụ đủ để điều tra mà không sao chép toàn bộ dữ liệu nhạy cảm:

- User hoặc principal ở tầng ứng dụng đã được xác thực.
- Tenant hoặc phạm vi nghiệp vụ mà request được phép truy cập.
- Request ID/opaque ID và trace ID.
- Thao tác nghiệp vụ, endpoint, index alias dự kiến và thời điểm.
- Số lượng hit hoặc trạng thái xử lý ở mức tổng hợp nếu phù hợp.
- Kết quả thành công/thất bại và mã lỗi đã chuẩn hóa.

Audit log của Elasticsearch bổ sung danh tính Elasticsearch, action thực tế, index liên quan và kết quả authorization. Khi hai lớp có cùng correlation ID, đội ngũ có thể đi từ một thao tác nghiệp vụ đến request Elasticsearch tương ứng.

### 5.3. Cẩn trọng với địa chỉ IP và proxy

Nếu Elasticsearch chỉ nhận kết nối từ reverse proxy, địa chỉ trong audit event có thể phản ánh địa chỉ peer mà node nhìn thấy, thường là proxy. Hãy giữ access log của proxy để biết client gốc và đường đi của request. Chỉ tin các forwarded header từ proxy được cấu hình tin cậy; không dùng một header do client tùy ý gửi làm bằng chứng nguồn IP.

Đồng bộ thời gian giữa gateway, ứng dụng, Elasticsearch và hệ thống log bằng NTP hoặc cơ chế thời gian chuẩn của hạ tầng. Sai lệch clock có thể khiến việc sắp xếp chuỗi sự kiện trở nên sai lệch dù correlation ID giống nhau.

## 6. Chuyển audit log đến hệ thống tập trung

File audit tại từng node hữu ích cho điều tra tại chỗ nhưng không đủ cho một cluster production. Nếu node hỏng, bị xóa hoặc bị xâm nhập, log chỉ lưu trên node đó có thể mất hoặc bị can thiệp. Hãy chuyển log đến hệ thống lưu trữ độc lập bằng Elastic Agent, Filebeat, Logstash hoặc công cụ thu thập log của tổ chức.

Luồng tổng quát:

```mermaid
flowchart LR
    A[Ứng dụng / API Gateway] -->|Request ID, trace ID| B[Elasticsearch nodes]
    B -->|Audit JSON files| C[Log shipper]
    A -->|Application logs| C
    C -->|TLS, authentication| D[Central logging / SIEM]
    D --> E[Search, dashboard, alert]
    D --> F[Retention / immutable archive]
```

### 6.1. Ví dụ thu thập file JSON

Nếu audit log được ghi theo NDJSON, một cấu hình Filebeat `filestream` có thể bắt đầu như sau. Đường dẫn là ví dụ; thay bằng `path.logs` thực tế của từng node:

```yaml
filebeat.inputs:
  - type: filestream
    id: elasticsearch-audit
    paths:
      - /var/log/elasticsearch/*_audit.json
    parsers:
      - ndjson:
          target: ""
          add_error_key: true
```

Trong triển khai thực tế, cần cấu hình output có xác thực và TLS, quản lý certificate, kiểm tra quyền đọc file, theo dõi trạng thái shipper và bảo đảm log rotation không làm mất dữ liệu. Nếu file format không phải NDJSON hoặc có wrapper riêng, điều chỉnh parser theo raw event thay vì giả định mọi dòng đều là JSON độc lập.

### 6.2. Giữ raw event và chuẩn hóa schema

Pipeline ingest có thể chuẩn hóa các trường như:

- `event.action`, `event.outcome`, `event.category`.
- `user.name`, `user.roles`, `source.ip`.
- `elasticsearch.audit.indices`, `elasticsearch.audit.request_path`.
- `elasticsearch.audit.opaque_id`, `elasticsearch.audit.realm`.
- `host.name`, `cloud.*`, `observer.*` tùy môi trường.

Tên trường cụ thể là lựa chọn của pipeline và integration. Cần lưu lại raw message hoặc raw event để giữ bằng chứng gốc và có thể parse lại khi schema thay đổi. Kiểm tra mapping để các trường dùng tìm kiếm/aggregation có kiểu phù hợp; tránh để cùng một trường lúc là chuỗi, lúc là object hoặc array không nhất quán.

### 6.3. Phân vùng và lưu trữ

Audit log có đặc điểm ghi liên tục và được truy vấn theo thời gian. Có thể lưu theo data stream hoặc index theo ngày/tuần, tùy lượng sự kiện và chính sách retention. Cần cân nhắc:

- Dung lượng theo số event/giây, kích thước trung bình và số ngày lưu.
- Replica, snapshot và khả năng khôi phục của hệ thống log tập trung.
- ILM/data stream lifecycle để rollover và xóa dữ liệu đúng hạn.
- Mã hóa khi truyền và khi lưu, quyền đọc log và phân tách trách nhiệm quản trị.
- Lưu bản sao độc lập hoặc immutable archive nếu yêu cầu điều tra cần chống sửa/xóa.

Không chỉ lưu audit log trong chính Elasticsearch cluster đang được kiểm toán. Nếu cluster bị mất quyền quản trị hoặc ngừng hoạt động, hệ thống có thể đồng thời mất cả dữ liệu lẫn bằng chứng. Dùng một đích lưu trữ độc lập hoặc kiến trúc có khả năng tiếp nhận log khi cluster nguồn gặp sự cố.

## 7. Tìm kiếm và phát hiện hành vi bất thường

Sau khi ingest, nên tạo dashboard và alert dựa trên danh tính, action, outcome, index, nguồn IP và thời gian. Ví dụ dưới đây giả định pipeline đã chuẩn hóa event theo ECS và lưu audit event trong data stream `logs-security.audit-*`.

### 7.1. Tìm các lần truy cập bị từ chối

```http
GET logs-security.audit-*/_search
{
  "size": 100,
  "sort": [
    { "@timestamp": { "order": "desc" } }
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "event.action": "access_denied" } },
        { "range": {
            "@timestamp": {
              "gte": "now-24h",
              "lte": "now"
            }
        }}
      ]
    }
  }
}
```

### 7.2. Theo dõi một service account trên index nhạy cảm

```http
GET logs-security.audit-*/_search
{
  "size": 100,
  "sort": [
    { "@timestamp": { "order": "desc" } }
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "user.name": "svc-orders-api" } },
        { "term": { "event.action": "access_granted" } },
        { "term": { "elasticsearch.audit.indices": "orders-2026.11" } },
        { "range": {
            "@timestamp": {
              "gte": "now-7d",
              "lte": "now"
            }
        }}
      ]
    }
  }
}
```

Truy vấn này chỉ hoạt động nếu ingest pipeline đã ánh xạ index name vào trường `elasticsearch.audit.indices` dạng phù hợp cho exact match. Nếu schema dùng tên trường hoặc kiểu dữ liệu khác, điều chỉnh query theo mapping thực tế.

### 7.3. Các quy tắc cảnh báo có giá trị

Một số tín hiệu nên cân nhắc đưa vào SIEM hoặc hệ thống alert:

- Nhiều lần `authentication_failed` từ một user, API key hoặc nguồn mạng trong khoảng thời gian ngắn.
- Một service account thường chỉ đọc một index nhưng bắt đầu truy cập nhiều index hoặc index nhạy cảm khác.
- `access_denied` tăng đột biến sau khi triển khai phiên bản ứng dụng hoặc thay đổi role mapping.
- `security_config_change` ngoài cửa sổ thay đổi đã được phê duyệt.
- `run_as_granted` hoặc `run_as_denied` xuất hiện từ ứng dụng không dùng impersonation theo thiết kế.
- Truy cập được cấp quyền từ nguồn mạng, thời gian hoặc node bất thường so với baseline.
- Một request ID có nhiều lần retry hoặc nhiều hành động khác thường trong thời gian ngắn.

Không nên tạo alert chỉ dựa trên một event đơn lẻ nếu hành vi đó bình thường trong hệ thống. Xây dựng baseline theo từng service account, nhóm index, lịch chạy batch và cửa sổ triển khai để giảm false positive.

## 8. Bảo vệ audit log và dữ liệu trong log

Audit log chứa thông tin nhạy cảm về danh tính, địa chỉ mạng, cấu trúc index và hành động của hệ thống. Người có quyền đọc audit log có thể suy ra cấu trúc dữ liệu và hoạt động của tổ chức; vì vậy, quyền truy cập log cần được quản lý như quyền truy cập dữ liệu bảo mật.

### 8.1. Hạn chế request body

Mặc định, không nên ghi request body nếu chưa có nhu cầu rõ ràng. Search body có thể chứa tên người dùng, email, mã đơn hàng, nội dung tìm kiếm hoặc dữ liệu cá nhân. Một số API body có thể chứa cấu hình hoặc payload nhạy cảm.

Nếu bật `xpack.security.audit.logfile.events.emit_request_body`, hãy xác định event nào thực sự cần body, ai được đọc log, cách che/masking trường nhạy cảm, thời hạn lưu và tác động dung lượng. Không dùng audit log như một nơi lưu bản sao query hoặc document source.

### 8.2. Bảo vệ file và đường truyền

- Giới hạn quyền đọc file audit cho tài khoản dịch vụ thu thập log và nhóm vận hành được ủy quyền.
- Dùng TLS và xác thực khi ship log đến hệ thống tập trung.
- Phân quyền riêng cho dashboard, index/data stream audit và chức năng export.
- Theo dõi việc xóa, thay đổi quyền hoặc ngừng shipper trên node nguồn.
- Lưu log ở hệ thống độc lập; dùng immutable storage nếu yêu cầu kiểm toán cần bảo đảm tính toàn vẹn.
- Đồng bộ thời gian và giữ thông tin node/cluster để xác định nguồn phát.

### 8.3. Retention và quyền riêng tư

Thời hạn lưu audit log cần dựa trên yêu cầu pháp lý, hợp đồng, chính sách bảo mật và khả năng điều tra. Lưu quá ngắn có thể mất bằng chứng trước khi sự cố được phát hiện; lưu vô thời hạn làm tăng rủi ro dữ liệu cá nhân và chi phí. Xác định lịch rollover, snapshot, archive và xóa dữ liệu có kiểm soát.

Không cho phép người bị kiểm toán có toàn quyền sửa hoặc xóa hệ thống lưu audit. Phân tách vai trò giữa quản trị Elasticsearch, quản trị pipeline log, người điều tra và người phê duyệt retention. Ghi lại các thao tác quản trị hệ thống audit ở nền tảng lưu trữ độc lập.

## 9. Kiểm thử audit logging

Trước khi đưa vào production, tạo một kế hoạch kiểm thử với user và index thử nghiệm. Không sử dụng tài khoản quản trị hoặc dữ liệu production nhạy cảm để tạo lỗi kiểm thử.

| Bài kiểm thử | Thao tác | Kết quả cần xác nhận |
| --- | --- | --- |
| Xác thực thành công | Gọi API bằng user/service account hợp lệ | Có event xác thực thành công theo cấu hình |
| Xác thực thất bại | Dùng credential thử nghiệm không hợp lệ | Có event thất bại; không ghi credential rõ vào log |
| Truy cập được phép | Đọc index mà role được cấp quyền | Có `access_granted` nếu event này được include |
| Truy cập bị từ chối | Gọi index ngoài phạm vi role | Có `access_denied` và tài nguyên liên quan nếu event cung cấp |
| Run as | Thực hiện request đại diện user khác trong môi trường test | Có dấu vết actor và effective user |
| Thay đổi bảo mật | Thay đổi role hoặc role mapping thử nghiệm | Có event thay đổi bảo mật theo phiên bản hỗ trợ |
| Correlation | Gửi request với `X-Opaque-Id` | Có thể nối event với application/gateway log |
| Log forwarding | Tạo event rồi kiểm tra data stream tập trung | Event đến đủ, parse đúng và không mất trường gốc |
| Rotation/retention | Tạo đủ log để kích hoạt rotation hoặc rollover ở môi trường test | Không mất event; quyền file và lifecycle đúng |

Sau kiểm thử, xác nhận cả chất lượng lẫn tính liên tục của log: event có timestamp đúng, node nguồn rõ ràng, index/action được parse đúng, alert hoạt động và pipeline phát hiện được khi shipper ngừng gửi. Một file log tồn tại trên node chưa chứng minh hệ thống kiểm toán tập trung đang nhận đủ dữ liệu.

## 10. Quy trình điều tra một lần truy cập dữ liệu

Khi nhận cảnh báo một tài khoản có thể đã đọc dữ liệu ngoài phạm vi, có thể đi theo trình tự:

1. Xác định thời gian, user/API key, index nhạy cảm và request ID từ cảnh báo hoặc application log.
2. Tìm audit event theo user, opaque ID, action và khoảng thời gian; lấy cả event thành công và thất bại liên quan.
3. Kiểm tra realm, roles, API key identity và thông tin `run_as` để xác định danh tính thực tế.
4. Đối chiếu nguồn IP ở audit log với access log của gateway/proxy; kiểm tra request có đi qua đường truy cập dự kiến không.
5. Kiểm tra log ứng dụng để biết tenant, thao tác nghiệp vụ, query context và số hit ở mức tổng hợp.
6. Kiểm tra security configuration change gần thời điểm đó, bao gồm user, role và role mapping.
7. Nếu cần xác định document cụ thể đã được trả về, dùng log nghiệp vụ hoặc telemetry ở tầng ứng dụng đã được thiết kế cho mục tiêu đó; không suy ra danh sách document từ `access_granted`.
8. Lưu bằng chứng gốc, ghi lại truy vấn điều tra và thời điểm thu thập; tuân thủ quy trình incident response của tổ chức.

Khi phát hiện credential bị lộ hoặc truy cập trái phép đang diễn ra, xử lý containment theo quy trình bảo mật: vô hiệu hóa hoặc xoay credential bị ảnh hưởng, giới hạn quyền, chặn nguồn truy cập nếu phù hợp và bảo toàn log trước khi thay đổi. Sau đó xác định phạm vi dữ liệu, khoảng thời gian và các hệ thống liên quan.

## 11. Lỗi thường gặp và cách khắc phục

### Chỉ thấy event thất bại, không thấy truy cập thành công

Kiểm tra `xpack.security.audit.logfile.events.include` có bao gồm `access_granted` và các sự kiện xác thực cần thiết hay không. Sau khi thay đổi, kiểm thử request được phép và xác nhận raw audit file có event. Một dashboard không hiển thị event cũng có thể do pipeline parse hoặc filter nhầm.

### Audit log không xuất hiện sau khi bật cấu hình

Kiểm tra cấu hình trên đúng node, trạng thái node sau restart, log khởi động, license/subscription, đường dẫn `path.logs`, quyền ghi file và cấu hình event include. Nếu chỉ cập nhật một node, request đi đến node khác có thể không được ghi theo cấu hình mong đợi.

### Audit log quá lớn

Đo event rate theo loại action, node và service account. Xem xét event include, loại trừ noise bằng cơ chế filter được phiên bản hỗ trợ, giảm request dư thừa và thiết kế rollover/retention. Không loại bỏ `access_granted` một cách vô thức nếu đây là yêu cầu kiểm toán cốt lõi.

### Không nối được request với log ứng dụng

Kiểm tra `X-Opaque-Id` có được gửi từ ứng dụng, có bị proxy loại bỏ và có được giữ trong raw audit event hay không. Đảm bảo ID không bị tạo lại giữa các retry nếu muốn nhóm chúng thành cùng một nghiệp vụ; có thể giữ thêm attempt ID riêng để phân biệt từng lần gọi.

### Audit event thiếu index hoặc user field

Không phải mọi event đều có cùng cấu trúc. Kiểm tra raw event trước, sau đó điều chỉnh ingest pipeline để xử lý các biến thể và giữ raw payload. Đừng coi trường không xuất hiện trong một event là giá trị rỗng có ý nghĩa nghiệp vụ.

### Có log ở node nhưng thiếu ở hệ thống tập trung

Kiểm tra quyền đọc file, file rotation, registry/state của shipper, backpressure, lỗi parse, TLS/authentication và giới hạn ingest. Theo dõi số event nhận ở nguồn và đích; thiết lập cảnh báo khi không có log mới từ một node trong khoảng thời gian bất thường.

## 12. Checklist triển khai

- [ ] Xác định mục tiêu kiểm toán, nhóm index nhạy cảm, event cần lưu và subscription/license hỗ trợ.
- [ ] Bật audit logging trên tất cả node cần theo dõi và xác nhận event được ghi thực tế.
- [ ] Bao gồm `access_granted` nếu cần truy vết truy cập được phép, cùng event thất bại và thay đổi bảo mật.
- [ ] Dùng user, service account và API key riêng cho từng workload; tránh tài khoản dùng chung.
- [ ] Giữ actor và effective user khi dùng `run_as`.
- [ ] Truyền `X-Opaque-Id` hoặc correlation ID xuyên suốt gateway, ứng dụng và Elasticsearch.
- [ ] Chuyển audit log đến hệ thống tập trung độc lập qua kết nối được bảo vệ.
- [ ] Giữ raw event, chuẩn hóa schema và kiểm tra mapping của các trường tìm kiếm.
- [ ] Hạn chế request body, che dữ liệu nhạy cảm và phân quyền đọc audit log.
- [ ] Thiết lập retention, snapshot/archive và immutable storage theo chính sách.
- [ ] Tạo dashboard/alert cho authentication failure, access denied, truy cập index nhạy cảm và security configuration change.
- [ ] Kiểm thử event coverage, log forwarding, rotation, alert và khả năng nối request với log ứng dụng.
- [ ] Nhớ rằng audit event không cung cấp đầy đủ lịch sử từng document đã trả về; bổ sung application-level audit khi nghiệp vụ yêu cầu.

Audit logging chỉ có giá trị khi sự kiện được ghi đủ, gắn đúng danh tính, chuyển đến nơi lưu trữ an toàn và có thể nối với luồng request thực tế. Thiết kế tốt sẽ giúp đội ngũ xác định ai đã thực hiện hành động nào trên index nào, phát hiện thay đổi bất thường và điều tra sự cố với bằng chứng có thể kiểm chứng.
