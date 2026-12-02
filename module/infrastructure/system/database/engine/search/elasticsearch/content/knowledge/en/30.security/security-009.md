# Che dữ liệu nhạy cảm, retention và yêu cầu tuân thủ

## 1. Mục tiêu và phạm vi

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch có thể lưu log, metric, event, hồ sơ khách hàng, nội dung hỗ trợ và dữ liệu nghiệp vụ. Nhiều document chứa thông tin nhận dạng cá nhân (PII), dữ liệu tài chính, định danh tài khoản, địa chỉ mạng hoặc bí mật vận hành. Những dữ liệu này cần được thu thập có mục đích, bảo vệ theo vai trò, lưu trong khoảng thời gian phù hợp và xóa khi hết nhu cầu hợp lệ.

Ba nhóm kỹ thuật thường bị nhầm lẫn:

- **Che/loại bỏ dữ liệu khi ingest**: biến đổi hoặc xóa giá trị nhạy cảm trước khi document được index. Ví dụ `redact`, `remove` hoặc tokenization ở tầng ứng dụng.
- **Giới hạn quyền đọc**: Field-level security (FLS) và document-level security (DLS) giới hạn field/document mà một role được đọc.
- **Retention và deletion**: Index Lifecycle Management (ILM), data stream lifecycle và Snapshot Lifecycle Management (SLM) quản lý thời gian lưu index, data stream và snapshot.

Các lớp này bổ trợ cho nhau. Một role không được đọc field không có nghĩa field đó đã bị xóa khỏi `_source`; một index đã bị xóa không có nghĩa mọi snapshot hoặc bản export cũng biến mất; một pipeline redact không thay thế việc giới hạn quyền truy cập và mã hóa dữ liệu.

Bài học dùng một hệ thống hỗ trợ khách hàng làm ví dụ. Event đầu vào có thể chứa email, IP và nội dung ticket. Hệ thống cần giữ thông tin đủ để phân tích sự cố, nhưng chỉ một nhóm nhỏ được đọc danh tính khách hàng. Log được lưu theo thời hạn xác định, còn snapshot và audit logs có retention riêng.

Sau bài học, người học có thể:

1. Phân loại dữ liệu nhạy cảm và xác định trường nào thật sự cần lưu.
2. Phân biệt redaction, masking, tokenization, pseudonymization, encryption và FLS/DLS.
3. Xây dựng ingest pipeline để redact dữ liệu trong trường văn bản và loại bỏ field không cần thiết.
4. Kiểm tra pipeline bằng Simulate API trước khi đưa vào index template.
5. Tạo role chỉ đọc với FLS/DLS và kiểm tra nguy cơ quyền từ nhiều role bị mở rộng.
6. Thiết lập retention cho index/data stream bằng ILM hoặc data stream lifecycle.
7. Quản lý snapshot retention độc lập với index retention.
8. Xử lý yêu cầu xóa dữ liệu và kiểm tra các bản sao còn lại.
9. Bảo vệ dữ liệu bằng least privilege, TLS, encryption at rest, keystore và audit logging.
10. Lập checklist kỹ thuật để hỗ trợ quy trình tuân thủ và kiểm toán.

## 2. Phân loại dữ liệu trước khi index

### 2.1. Xác định nhóm dữ liệu

Không nên bắt đầu bằng cách bật một processor cho mọi field. Trước hết, lập data inventory và xác định mục đích sử dụng:

| Nhóm | Ví dụ | Rủi ro | Cách xử lý thường gặp |
| --- | --- | --- | --- |
| Định danh trực tiếp | Họ tên, email, số điện thoại, số giấy tờ | Nhận diện một cá nhân | Không thu thập nếu không cần; redact, remove hoặc lưu trong index giới hạn quyền. |
| Định danh gián tiếp | IP, device ID, session ID, vị trí | Có thể liên kết với người dùng hoặc thiết bị | Giảm độ chi tiết, rút ngắn retention hoặc pseudonymize. |
| Dữ liệu nghiệp vụ | Ticket ID, trạng thái đơn, loại lỗi | Có thể tiết lộ hoạt động của khách hàng | Giới hạn theo tenant/nhóm và mục đích. |
| Bí mật xác thực | Password, token, API key, session secret | Có thể cấp quyền truy cập hệ thống | Không index; loại bỏ khỏi log và lưu trong secret manager/keystore. |
| Dữ liệu tài chính/sức khỏe | Số tài khoản, giao dịch, hồ sơ sức khỏe | Tác động lớn nếu bị lộ | Tách vùng dữ liệu, mã hóa, kiểm soát truy cập chặt và retention rõ ràng. |
| Dữ liệu vận hành | Stack trace, request body, audit event | Có thể vô tình chứa PII hoặc secret | Scrub trước khi index; giới hạn người đọc và retention riêng. |

Một field có thể thuộc nhiều nhóm. Ví dụ IP vừa là dữ liệu kỹ thuật vừa có thể là dữ liệu cá nhân trong bối cảnh cụ thể. Việc phân loại phải dựa vào mục đích, khả năng liên kết và chính sách của tổ chức.

### 2.2. Data minimization

Chỉ index dữ liệu cần cho truy vấn, vận hành hoặc bằng chứng được phê duyệt:

- Không ghi password, bearer token, API key, cookie hoặc private key vào document.
- Tránh lưu toàn bộ request/response body nếu chỉ cần status, latency và route.
- Không nhân bản field nhạy cảm vào `message`, `event.original`, `labels`, `metadata` hoặc field debug khác.
- Nếu chỉ cần đối chiếu khách hàng, cân nhắc dùng `customer_ref` thay cho email/phone.
- Tách dữ liệu nhận dạng khỏi dữ liệu phân tích nếu hai nhóm người dùng có quyền khác nhau.
- Xác định chủ sở hữu dữ liệu, mục đích, nguồn, nơi lưu, thời hạn và quy trình xóa.

Không coi việc đặt tên field là `private`, `hidden` hoặc `secret` như một biện pháp bảo mật. Elasticsearch không tự hiểu ý nghĩa nhạy cảm của tên field.

### 2.3. Thiết kế hai vùng dữ liệu

Một thiết kế thường hữu ích là tách vùng raw có quyền truy cập rất hạn chế khỏi vùng analytics đã được làm sạch:

```mermaid
flowchart LR
    A["Application / Partner API"] --> B["Ingest validation"]
    B --> C["Redact / Remove / Tokenize"]
    C --> D["Sanitized data stream"]
    B -. "Only when justified" .-> E["Restricted raw index"]
    D --> F["Analyst role: FLS / DLS"]
    E --> G["Privacy / incident response role"]
    D --> H["Lifecycle retention"]
    E --> I["Shorter, separately approved retention"]
```

Nếu nghiệp vụ bắt buộc giữ raw payload, cần xác định rõ ai được đọc, vì sao cần, lưu bao lâu và có thể xóa theo subject/tenant như thế nào. Không tạo raw index chỉ để phòng trường hợp tương lai có thể cần.

## 3. Phân biệt các kỹ thuật che dữ liệu

| Kỹ thuật | Kết quả | Có thể khôi phục giá trị gốc? | Vai trò trong Elasticsearch |
| --- | --- | --- | --- |
| Redaction | Thay phần nhạy cảm bằng placeholder, ví dụ `<EMAIL>` | Không từ giá trị đã redact | Ingest `redact` processor cho nội dung chuỗi. |
| Masking hiển thị | Ví dụ chỉ hiện bốn số cuối của số thẻ | Giá trị gốc vẫn tồn tại ở nơi khác | Thường thực hiện ở ứng dụng hoặc pipeline tạo field hiển thị. |
| Tokenization | Thay giá trị bằng token ngẫu nhiên/ổn định | Có nếu có vault/bảng ánh xạ được bảo vệ | Thường làm ở ứng dụng hoặc dịch vụ tokenization trước khi index. |
| Pseudonymization | Thay định danh bằng mã giả, có thể liên kết giữa các event | Có thể liên kết lại nếu còn key hoặc thông tin bổ trợ | Tạo field như `customer_ref`; kiểm soát key/mapping ngoài index phân tích. |
| Anonymization | Biến đổi để không còn nhận diện cá nhân hợp lý | Không nên có khả năng khôi phục thực tế | Cần đánh giá nguy cơ tái nhận dạng; không chỉ đổi tên field. |
| Encryption | Biến giá trị thành ciphertext | Có, khi có key | Bảo vệ dữ liệu lưu trữ/truyền; mã hóa field ở ứng dụng làm giảm khả năng search trực tiếp. |
| FLS/DLS | Ẩn field/document khỏi một role khi đọc | Dữ liệu gốc vẫn nằm trong index | Role-based read access, không phải biến đổi dữ liệu. |

Hash đơn giản không mặc nhiên là anonymization. Email hoặc số điện thoại có không gian giá trị nhỏ có thể bị dò bằng dictionary attack. Nếu cần token ổn định để join, ưu tiên HMAC với secret key được quản lý ngoài document; không lưu key trong `_source`, script params công khai hoặc log. Token có thể liên kết nhiều hoạt động nên vẫn có thể là dữ liệu cá nhân theo bối cảnh.

Masking chỉ ở UI không ngăn người dùng truy vấn trực tiếp Elasticsearch. Ngược lại, FLS chỉ giới hạn dữ liệu đọc qua quyền Elasticsearch, không biến `_source` thành dữ liệu đã xóa.

## 4. Redact dữ liệu ngay lúc ingest

### 4.1. Redact processor hoạt động thế nào?

Redact processor dùng Grok rules để tìm nội dung phù hợp trong một field kiểu chuỗi và thay phần khớp bằng placeholder. Ví dụ email có thể thành `<EMAILADDRESS>` và IP thành `<IP>`. Processor thay mọi lần xuất hiện của pattern đã khớp trong field được chỉ định.

Các giới hạn cần hiểu:

- Processor xử lý field chuỗi được chỉ định; không tự quét mọi field trong document.
- Pattern chỉ nhận diện những dạng dữ liệu đã được mô tả. Một regex/Grok pattern không thể bảo đảm nhận diện mọi cách viết email, số điện thoại hoặc định danh.
- Nội dung trong field khác, nested object, attachment hoặc bản sao `event.original` vẫn có thể chứa giá trị gốc.
- Redact processor là tính năng thương mại và cần license phù hợp.
- `skip_if_unlicensed: true` khiến processor bỏ qua redact khi license không đủ. Không dùng tùy chọn này nếu chính sách yêu cầu phải redact trước khi index.

Với dữ liệu cấu trúc như `customer.email`, thường nên remove field hoặc tokenization ở tầng ứng dụng. Redact phù hợp hơn với nội dung tự do như `message`, `comment` hoặc `request_summary`.

### 4.2. Mô phỏng pipeline trước khi lưu

Ví dụ ticket chứa email và IP trong message. Pipeline thay các pattern đó bằng placeholder, loại email có cấu trúc khỏi document và ghi phiên bản chính sách đã áp dụng:

```http
POST /_ingest/pipeline/_simulate?verbose=true
{
  "pipeline": {
    "description": "Redact PII from support events",
    "processors": [
      {
        "redact": {
          "tag": "redact-message-pii",
          "field": "message",
          "patterns": [
            "%{EMAILADDRESS:EMAIL}",
            "%{IP:IP}"
          ],
          "ignore_missing": true,
          "prefix": "<",
          "suffix": ">"
        }
      },
      {
        "remove": {
          "tag": "remove-structured-email",
          "field": "customer.email",
          "ignore_missing": true
        }
      },
      {
        "set": {
          "tag": "mark-redaction-policy",
          "field": "privacy.redaction_policy",
          "value": "support-pii-v1"
        }
      }
    ]
  },
  "docs": [
    {
      "_index": "support-events-lab",
      "_id": "ticket-1001",
      "_source": {
        "ticket_id": "ticket-1001",
        "tenant_id": "tenant-42",
        "customer": {
          "email": "mai@example.com"
        },
        "message": "Please contact mai@example.com from 203.0.113.10 about the failed login."
      }
    }
  ]
}
```

Kết quả mong đợi:

```json
{
  "ticket_id": "ticket-1001",
  "tenant_id": "tenant-42",
  "customer": {},
  "message": "Please contact <EMAIL> from <IP> about the failed login.",
  "privacy": {
    "redaction_policy": "support-pii-v1"
  }
}
```

Tên placeholder có thể khác tùy pattern và version. Hãy kiểm tra output thực tế của cluster. Điểm cần xác nhận là email/IP đã biến mất ở tất cả field được đưa qua pipeline và không còn bản sao raw trong document.

Vì redact processor cần license phù hợp, hãy kiểm tra entitlement của môi trường trước khi triển khai. Mặc định processor lỗi nếu license không đủ; giữ hành vi fail-closed khi không được phép index dữ liệu chưa redact. Nếu không có license, thực hiện redaction ở ứng dụng hoặc một dịch vụ ingest được kiểm soát và test tương đương trước khi gửi dữ liệu vào Elasticsearch.

### 4.3. Lưu pipeline và gắn vào index template

Sau khi simulation đạt yêu cầu, lưu pipeline:

```http
PUT /_ingest/pipeline/support-pii-redaction-v1
{
  "description": "Redact sensitive support event content before indexing",
  "processors": [
    {
      "redact": {
        "tag": "redact-message-pii",
        "field": "message",
        "patterns": [
          "%{EMAILADDRESS:EMAIL}",
          "%{IP:IP}"
        ],
        "ignore_missing": true,
        "prefix": "<",
        "suffix": ">"
      }
    },
    {
      "remove": {
        "tag": "remove-structured-email",
        "field": "customer.email",
        "ignore_missing": true
      }
    },
    {
      "set": {
        "tag": "mark-redaction-policy",
        "field": "privacy.redaction_policy",
        "value": "support-pii-v1"
      }
    }
  ]
}
```

Gắn pipeline làm default pipeline của data stream qua index template:

```http
PUT /_index_template/support-events-template
{
  "index_patterns": [
    "logs-support-events-*"
  ],
  "priority": 300,
  "data_stream": {},
  "template": {
    "settings": {
      "index.default_pipeline": "support-pii-redaction-v1"
    },
    "mappings": {
      "properties": {
        "ticket_id": {
          "type": "keyword"
        },
        "tenant_id": {
          "type": "keyword"
        },
        "status": {
          "type": "keyword"
        },
        "message": {
          "type": "text"
        },
        "privacy": {
          "properties": {
            "redaction_policy": {
              "type": "keyword"
            }
          }
        },
        "@timestamp": {
          "type": "date"
        }
      }
    }
  }
}
```

Tạo data stream mới sau khi template đã được lưu:

```http
PUT /_data_stream/logs-support-events-prod
```

Đọc lại template và pipeline để xác nhận tên tham chiếu đúng. Khi gửi document vào data stream, default pipeline sẽ được áp dụng trước khi document được index.

### 4.4. Tránh những đường lọt dữ liệu

Kiểm tra các bản sao thường bị bỏ quên:

- `event.original`, `message`, `error.stack_trace` hoặc raw request body.
- Nested fields như `customer.email`, `customer.phone`, `user.name`.
- Fields do enrich hoặc script processor thêm vào.
- Failure store, dead-letter index và retry queue.
- Audit log, application log, APM payload và snapshot.
- Các data stream/indices cũ được tạo trước khi template có pipeline.

Nếu pipeline chỉ redact `message` nhưng `event.original` vẫn chứa toàn bộ message gốc, dữ liệu vẫn có thể bị lộ qua field còn lại.

### 4.5. Kiểm thử hồi quy

Tạo fixture cho email viết thường/hoa, IP IPv4/IPv6, nhiều lần xuất hiện, field thiếu/null, message có Unicode, chuỗi không khớp pattern và dữ liệu cấu trúc ở nested object. So sánh `_source` sau pipeline với expected output.

Không dùng một pattern mẫu làm bằng chứng rằng toàn bộ PII đã được loại bỏ. Cần kiểm thử theo định dạng dữ liệu thực tế và rà soát các field mới khi upstream thay đổi schema.

## 5. Giới hạn quyền đọc bằng FLS và DLS

### 5.1. Field-level security

FLS cho phép role chỉ đọc các field đã được cấp. Ví dụ nhân viên phân tích có thể đọc ticket ID, thời gian, trạng thái và message đã redact, nhưng không được đọc email hoặc số điện thoại.

```http
POST /_security/role/support_analyst_read
{
  "indices": [
    {
      "names": [
        "logs-support-events-*"
      ],
      "privileges": [
        "read"
      ],
      "field_security": {
        "grant": [
          "@timestamp",
          "ticket_id",
          "tenant_id",
          "message",
          "status",
          "privacy.redaction_policy"
        ]
      }
    }
  ]
}
```

Role chỉ cho phép đọc những field được liệt kê. Nếu cần loại một field khỏi tập được cấp rộng, có thể dùng `except`:

```json
{
  "field_security": {
    "grant": [
      "*"
    ],
    "except": [
      "customer.email",
      "customer.phone",
      "customer.national_id"
    ]
  }
}
```

Để hạn chế cả field và multi-fields, phải loại field gốc và wildcard của multi-fields. Ví dụ loại `customer.email` và `customer.email.*` nếu mapping có multi-fields. Không đặt FLS trên alias field; hãy bảo vệ tên field cụ thể.

### 5.2. Document-level security

DLS giới hạn document mà role được đọc bằng một Query DSL filter. Ví dụ nhân viên chỉ xem ticket của tenant `tenant-42`:

```http
POST /_security/role/tenant_42_support_read
{
  "indices": [
    {
      "names": [
        "logs-support-events-*"
      ],
      "privileges": [
        "read"
      ],
      "query": {
        "term": {
          "tenant_id": "tenant-42"
        }
      },
      "field_security": {
        "grant": [
          "@timestamp",
          "ticket_id",
          "tenant_id",
          "message",
          "status",
          "privacy.redaction_policy"
        ]
      }
    }
  ]
}
```

Role này kết hợp DLS và FLS: document phải thuộc tenant được phép và chỉ các field đã grant mới được trả về qua document-based read APIs.

### 5.3. Những giới hạn phải kiểm tra

- FLS/DLS được thiết kế cho tài khoản có quyền đọc. Không dùng role có FLS/DLS để thực hiện write operations.
- Nếu role khác cấp quyền rộng trên cùng index mà không có FLS/DLS, quyền tổng hợp có thể rộng hơn dự kiến.
- Nếu bỏ qua `field_security`, role mặc định có thể đọc tất cả field; nếu bỏ qua DLS `query`, role có thể đọc tất cả document được index privilege cho phép.
- Nhiều role được kết hợp theo hướng hợp quyền: FLS là union các field được cấp; DLS là OR các query. Một role không có giới hạn tương ứng có thể làm mất hiệu lực giới hạn từ role khác.
- DLS không ngăn mọi suy luận từ aggregation/statistics. Người dùng có thể học được thông tin tổng hợp về document không được phép đọc.
- Field multi-fields được lưu như field độc lập; loại field cha không tự động loại các multi-fields.
- DLS/FLS không phải masking vật lý. Giá trị gốc vẫn tồn tại trong index và có thể được đọc bởi role có quyền rộng hơn.

Nếu cần phân vùng tenant hoặc dữ liệu có yêu cầu cô lập mạnh, cân nhắc tách index/data stream hoặc cluster theo ranh giới bảo mật thay vì phụ thuộc hoàn toàn vào DLS/FLS. Kiểm tra toàn bộ role của user, API keys và service accounts trước khi cấp quyền production.

### 5.4. Kiểm thử quyền bằng từng principal

Sau khi tạo role, gán role cho user/service account theo quy trình quản lý identity của tổ chức. Đăng nhập bằng đúng principal đó và kiểm tra:

1. Search document thuộc tenant được cấp.
2. Search document thuộc tenant khác; không được trả về.
3. GET document và `_source` không hiển thị field bị hạn chế.
4. Aggregation không làm lộ số lượng/term nhạy cảm ngoài phạm vi.
5. User không thể dùng update/bulk write trên index có FLS/DLS.
6. Không có role thứ hai cấp `read` rộng hơn làm vô hiệu giới hạn.

Không xác minh bằng tài khoản `superuser`, vì tài khoản đó không đại diện cho quyền thực tế của analyst.

## 6. Thiết kế retention cho index và data stream

### 6.1. Lập retention schedule

Retention phải xuất phát từ mục đích sử dụng, yêu cầu hợp đồng, chính sách nội bộ và quy định áp dụng. Không có một thời hạn chung phù hợp cho mọi index:

| Loại dữ liệu | Mục đích | Quyết định retention cần có |
| --- | --- | --- |
| Security/authentication events | Điều tra truy cập và sự cố | Thời gian đủ cho detection, investigation và audit. |
| Application logs | Debug và reliability | Giữ đủ cho vận hành; redact PII trước khi lưu. |
| Customer support events | Theo dõi ticket và chất lượng dịch vụ | Theo vòng đời ticket/hợp đồng; tách raw identity nếu cần. |
| Financial/audit records | Bằng chứng giao dịch và kiểm toán | Theo yêu cầu pháp lý/hợp đồng được xác nhận bởi bộ phận phụ trách. |
| Metrics | Phân tích xu hướng | Có thể downsample dữ liệu cũ trước khi xóa. |
| Failure store / dead-letter | Điều tra ingest lỗi | Retention riêng, thường ngắn hơn dữ liệu đã ingest thành công. |
| Snapshots | Disaster recovery | Retention riêng với index; phải tính đến dữ liệu nhạy cảm còn trong backup. |

Mỗi policy cần ghi rõ data owner, purpose, retention start point, thời hạn, ngoại lệ legal hold, người có quyền xóa, snapshot policy và bằng chứng sau khi xóa.

### 6.2. ILM cho index và data stream

Index Lifecycle Management tự động rollover, chuyển phase và xóa index cũ. Với data stream, ILM quản lý các backing indices theo policy gắn trong index template.

ILM có trên versioned Elastic Stack nhưng không có trong Elasticsearch Serverless. Với Serverless, dùng data stream lifecycle hoặc cơ chế data lifecycle được deployment hỗ trợ.

Ví dụ policy giữ security/support events trong 365 ngày sau rollover:

```http
PUT /_ilm/policy/support-events-365d
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "30gb",
            "max_age": "30d"
          }
        }
      },
      "delete": {
        "min_age": "365d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

Trong index template của data stream, thêm ILM policy vào settings:

```json
{
  "settings": {
    "index.default_pipeline": "support-pii-redaction-v1",
    "index.lifecycle.name": "support-events-365d"
  }
}
```

Đoạn trên là phần settings cần có trong template đã tạo ở mục 4.3; khi cập nhật index template, gửi lại toàn bộ template definition gồm index pattern, data_stream, mappings và settings. Tên policy phải khớp với policy đã tạo.

Kiểm tra policy và trạng thái từng backing index:

```http
GET /_ilm/policy/support-events-365d
GET /logs-support-events-prod/_ilm/explain
```

Điểm cần lưu ý:

- Với policy có rollover, `min_age` của phase sau hot được tính từ thời điểm rollover, không đơn giản từ thời điểm index được tạo.
- Index chưa rollover có thể có age tính từ creation date.
- ILM chạy theo chu kỳ nền; đến tuổi retention không có nghĩa index bị xóa đúng tại giây đó.
- Policy chỉ có hiệu lực trên index/data stream đã được gắn policy qua index template hoặc settings.
- Kiểm tra trạng thái ILM và lỗi action; đừng giả định policy đã áp dụng chỉ vì API PUT policy trả thành công.

### 6.3. Data stream lifecycle

Data stream lifecycle là cơ chế đơn giản hơn cho data streams, tập trung vào rollover và retention; không dùng để quản lý index độc lập. Có thể đặt retention cho data stream hiện có:

```http
PUT /_data_stream/logs-support-events-prod/_lifecycle
{
  "data_retention": "365d"
}

GET /_data_stream/logs-support-events-prod/_lifecycle
```

Retention của data stream là thời gian tối thiểu dữ liệu được giữ. Sau khi thời gian này trôi qua, Elasticsearch được phép xóa backing index ở một lần chạy lifecycle tiếp theo; nó không cam kết xóa đúng thời điểm retention vừa hết.

Nếu stream không có data retention riêng và cũng không có global default/max retention, dữ liệu có thể được giữ vô thời hạn. Data stream lifecycle chỉ áp dụng cho data streams, không áp dụng cho index độc lập.

Data stream lifecycle có thể nhận thêm global default/max retention:

```http
PUT /_cluster/settings
{
  "persistent": {
    "data_streams.lifecycle.retention.default": "90d",
    "data_streams.lifecycle.retention.max": "365d"
  }
}
```

`default` áp dụng cho data streams không tự cấu hình retention; `max` giới hạn retention tối đa. Kiểm tra effective retention thay vì chỉ nhìn giá trị cấu hình riêng của stream.

Chọn một cơ chế lifecycle làm chủ cho mỗi backing index. Không cấu hình ILM và data stream lifecycle chồng lấn mà không hiểu `index.lifecycle.prefer_ilm` và lifecycle owner đang có hiệu lực. Tính năng, API và availability khác nhau theo version/deployment; kiểm tra tài liệu đúng cluster trước khi triển khai.

### 6.4. Retention và thời điểm dữ liệu được xóa

Retention thường là minimum retention, không phải lịch xóa chính xác:

- ILM phải hoàn tất các action ở phase trước và chờ lần chạy policy tiếp theo.
- Data stream lifecycle dựa trên generation time của backing index đã rollover; điều này giúp bảo đảm dữ liệu trong backing index đã vượt thời hạn tối thiểu.
- Index có thể được giữ lâu hơn nếu policy bị lỗi, allocation bị chặn hoặc lifecycle bị tạm dừng.
- Dữ liệu late-arriving cần được xem xét riêng vì tuổi backing index không nhất thiết bằng timestamp nghiệp vụ của từng document.

Với yêu cầu xóa theo tuổi từng document, không thể giả định delete phase của ILM sẽ xóa đúng từng document theo field timestamp. Cần thiết kế index partitioning theo thời gian, delete-by-query có kiểm soát hoặc data model khác phù hợp.

## 7. Xóa dữ liệu và quản lý snapshot

### 7.1. Xóa một nhóm document

Khi có yêu cầu xóa dữ liệu theo customer reference, có thể dùng Delete by Query:

```http
POST /logs-support-events-prod/_delete_by_query?conflicts=proceed&wait_for_completion=true
{
  "query": {
    "term": {
      "customer_ref": "cust-token-7f3a"
    }
  }
}
```

Chỉ dùng identifier đã được xác minh và giới hạn đúng data streams/indices. Đọc response, kiểm tra `deleted`, `version_conflicts`, `failures` và các index được xử lý. Nếu chạy bất đồng bộ, theo dõi task đến khi hoàn tất.

Delete by Query hoạt động trên snapshot của index/data stream tại thời điểm request bắt đầu. Document thay đổi giữa lúc lấy snapshot và lúc delete có thể tạo version conflict. Không coi HTTP 200 là bằng chứng mọi document đã được xóa; cần kiểm tra số lượng, failures và truy vấn xác minh sau thao tác.

### 7.2. Xóa toàn bộ index

Nếu retention yêu cầu loại bỏ cả một index đã hết hạn, ILM delete phase là cách phù hợp. API delete index có thể dùng cho thao tác quản trị thủ công, nhưng cần chỉ định chính xác tên index và xác nhận data owner:

```http
DELETE /support-events-archive-2024.01
```

Không dùng wildcard rộng như `DELETE /logs-*` trong runbook xóa dữ liệu. Data stream có write backing index hiện tại với quy tắc riêng; ưu tiên lifecycle hoặc API phù hợp với data stream thay vì tự xóa backing index đang hoạt động.

### 7.3. Xóa index không tự xóa snapshot

Snapshot là bản sao độc lập phục vụ backup/restore. Xóa index hoặc document trong cluster không tự động xóa bản dữ liệu đã được snapshot trước đó. Vì vậy, khi xử lý yêu cầu erasure, phải rà soát:

- Các snapshot repository và snapshot chứa index/document đó.
- SLM policy và retention rules.
- Snapshot export ra kho lưu trữ khác.
- Data lake, SIEM, log archive, downstream index và bản export.
- Failure store, dead-letter queue, audit logs và backup ứng dụng.
- Bản sao ở môi trường test/staging hoặc cluster DR.

SLM có thể tự động tạo và xóa snapshot theo policy:

```http
PUT /_slm/policy/support-security-snapshots
{
  "schedule": "0 30 1 * * ?",
  "name": "<support-security-{now/d}>",
  "repository": "secure-repository",
  "config": {
    "indices": [
      "logs-support-events-*"
    ],
    "include_global_state": false
  },
  "retention": {
    "expire_after": "90d",
    "min_count": 7,
    "max_count": 90
  }
}
```

Tên repository là placeholder; phải thay bằng repository đã đăng ký. SLM retention rules chỉ áp dụng cho snapshot được tạo bởi chính policy đó. Snapshot tạo thủ công hoặc từ policy khác cần được quản lý riêng.

### 7.4. Xử lý legal hold và ngoại lệ

Elasticsearch không tự xác định một document đang thuộc legal hold. Tổ chức phải có quy trình ghi nhận hold, owner, phạm vi, ngày bắt đầu/kết thúc và người phê duyệt.

Khi có hold:

1. Xác định chính xác index/data stream, snapshot và hệ thống downstream thuộc phạm vi.
2. Tạm ngăn lifecycle xóa dữ liệu trong phạm vi hold theo quy trình đã phê duyệt.
3. Giới hạn quyền đọc và quyền thay đổi dữ liệu trong thời gian hold.
4. Ghi audit evidence cho việc đặt, thay đổi và gỡ hold.
5. Khi hold kết thúc, đánh giá lại retention và chạy xóa phần đã hết thời hạn.

Không xóa hoặc chỉnh sửa snapshot repository thủ công để xử lý hold. Cần dùng Snapshot API/SLM và quy trình backup được hỗ trợ.

### 7.5. Xác nhận sau khi xóa

Một quy trình erasure hoàn chỉnh nên có:

- Request ID và chủ thể/tenant được xác minh.
- Truy vấn xác định chính xác document/index cần xóa.
- Kết quả delete API và danh sách failure/conflict.
- Truy vấn xác minh không còn dữ liệu trong vùng online.
- Đối chiếu snapshot/backup retention và hệ thống downstream.
- Bằng chứng phê duyệt ngoại lệ nếu dữ liệu còn trong backup theo chu kỳ.

Delete trong Elasticsearch không phải cam kết forensic wipe ngay lập tức mọi byte trên media. Lucene segment, replica, snapshot và backup có vòng đời vật lý riêng. Nếu yêu cầu xóa có mức bảo đảm cao, cần phối hợp quy trình backup expiration, disk lifecycle và key management ngoài API delete thông thường.

## 8. Bảo vệ dữ liệu khi truyền và khi lưu

### 8.1. TLS cho client và node-to-node

Client applications nên kết nối qua HTTPS/TLS để bảo vệ dữ liệu truyền giữa ứng dụng và Elasticsearch. Node-to-node transport là đường truyền bảo mật trọng yếu; Elasticsearch dùng TLS/mTLS để xác thực và mã hóa giao tiếp giữa các node trong cấu hình bảo mật tiêu chuẩn hiện hành.

Kiểm tra:

- HTTP TLS đã bật trên endpoint client và certificate còn hạn.
- Certificate SAN/hostname khớp endpoint mà client sử dụng.
- Client trust đúng CA; không tắt certificate verification trong production.
- Transport TLS/mTLS bảo vệ mọi node trong cluster.
- Certificate rotation có lịch, owner và quy trình rollback.

Không gửi password, API key hoặc dữ liệu cá nhân qua HTTP không mã hóa trên mạng không tin cậy.

### 8.2. Encryption at rest

Encryption at rest phụ thuộc deployment:

| Deployment | Tình trạng |
| --- | --- |
| Elastic Cloud Hosted | Được mã hóa at rest mặc định; có thể chọn customer-managed key theo dịch vụ hỗ trợ. |
| Elastic Cloud Serverless | Được mã hóa at rest mặc định và security do Elastic quản lý. |
| Self-managed | Không có disk encryption mặc định; cấu hình mã hóa ở tầng host/storage như dm-crypt hoặc công nghệ tương đương. |
| ECK/ECE | Không mặc định có encryption at rest; cần thiết kế encryption ở hạ tầng lưu trữ. |

Encryption at rest bảo vệ media khi bị truy cập vật lý trái phép, nhưng không ngăn user có quyền Elasticsearch đọc dữ liệu qua API. Vẫn cần authentication, authorization, TLS, key management và audit.

### 8.3. Keystore và secret management

Không đặt password, cloud credential, API key hoặc token nhạy cảm trong document, index template, script source, pipeline parameter hay file cấu hình thường.

Elasticsearch keystore lưu secure settings được mã hóa at rest. Mỗi node self-managed có keystore riêng; các secure settings cần được phân phối đồng bộ theo hướng dẫn của deployment. Với secret của ứng dụng, ưu tiên secret manager/KMS phù hợp và API key có quyền tối thiểu, thời hạn/rotation rõ ràng.

Không dùng một API key superuser cho nhiều ứng dụng. Tạo key theo workload, giới hạn index/cluster privileges, theo dõi usage và thu hồi khi không còn cần.

## 9. Audit logging và bằng chứng tuân thủ

### 9.1. Audit logging ghi nhận điều gì?

Audit logging có thể ghi nhận các sự kiện như:

- Authentication failures và refused connections.
- Authorization decisions, access denied/granted theo cấu hình.
- Security configuration changes, user/role/API key changes.
- Các sự kiện phục vụ điều tra hoạt động bất thường.

Audit logging bị tắt mặc định và chỉ có ở một số subscription levels. Khi bật, log được ghi thành file audit riêng trên từng node. Với deployment orchestration, phải forward log sang monitoring deployment; nếu không, log có thể chỉ tồn tại ở container/node và khó truy cập tập trung.

### 9.2. Bật audit logging

Với Elastic Stack 9.5 trở lên, setting audit logging của Elasticsearch là dynamic:

```http
PUT /_cluster/settings
{
  "persistent": {
    "xpack.security.audit.enabled": true
  }
}
```

Với phiên bản 9.4 trở xuống, cấu hình `xpack.security.audit.enabled: true` trong `elasticsearch.yml` trên mọi node và thực hiện rolling restart theo hướng dẫn phiên bản.

Audit logs cần được forward đến hệ thống monitoring/security riêng, có access control và retention riêng. Không để chỉ một node giữ log vì node đó có thể mất cùng sự cố đang được điều tra.

### 9.3. Bảo vệ chính audit log

Audit log có thể tiết lộ username, IP, index name, request metadata và hoạt động truy cập. Vì vậy:

- Chỉ security/audit team được đọc audit index hoặc log archive.
- Không gửi request body vào audit log nếu chưa đánh giá nguy cơ chứa PII/secret.
- Lọc event types theo use case; bật toàn bộ event có thể tạo volume rất lớn.
- Correlate request IDs giữa nhiều node để điều tra một client request.
- Đặt retention và snapshot policy riêng cho audit logs.
- Theo dõi log shipping failure, disk usage và audit gaps.

Audit log không tự chứng minh hệ thống tuân thủ. Nó cung cấp bằng chứng kỹ thuật; tổ chức vẫn cần chính sách, phân quyền, review định kỳ và quy trình incident response.

## 10. Ánh xạ yêu cầu tuân thủ thành kiểm soát kỹ thuật

Elasticsearch cung cấp cơ chế kỹ thuật để hỗ trợ bảo vệ dữ liệu, nhưng không tự quyết định cơ sở pháp lý, mục đích xử lý, thời hạn bắt buộc hoặc nghĩa vụ thông báo. Những yêu cầu này phụ thuộc quốc gia, ngành, hợp đồng và vai trò của tổ chức trong hoạt động xử lý dữ liệu. Cần để bộ phận pháp chế/privacy/security xác nhận nghĩa vụ áp dụng.

| Yêu cầu quản trị | Kiểm soát dữ liệu | Cơ chế Elasticsearch/hạ tầng | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| Purpose limitation | Chỉ index field phục vụ mục đích đã phê duyệt | Data minimization, ingest pipeline, schema review | Data inventory, field owner, pipeline version |
| Access control | Chỉ đúng người/ứng dụng được đọc | Native users/roles, API keys, index privileges, FLS/DLS | Role review, API key inventory, audit events |
| Confidentiality | Bảo vệ khi truyền và lưu | HTTPS/TLS, transport mTLS, disk encryption, keystore | TLS/certificate inventory, KMS/keystore procedure |
| Retention limitation | Không lưu lâu hơn thời hạn đã định | ILM, data stream lifecycle, SLM | Policy, effective retention, lifecycle explain, SLM history |
| Erasure | Xóa đúng chủ thể và phạm vi | Delete by Query, delete index, snapshot expiration, downstream deletion | Request ID, query, delete response, verification evidence |
| Accountability | Có thể truy vết hành động quan trọng | Audit logging, monitoring, incident logs | Audit log archive, retention, access review |
| Data residency | Dữ liệu ở region/zone được phép | Deployment region, repository location, network policy | Region inventory, repository location, transfer assessment |
| Incident response | Phát hiện và điều tra truy cập bất thường | Audit logs, alerting, snapshot/restore, access revocation | Incident timeline, affected indices, remediation record |

### 10.1. Quản lý data residency và luồng dữ liệu

Kiểm tra không chỉ Elasticsearch cluster mà toàn bộ nơi dữ liệu có thể đi đến:

- Region/cloud account nơi cluster chạy.
- Snapshot repository và backup region.
- Monitoring deployment nhận audit/diagnostic logs.
- SIEM, data lake, observability platform và hệ thống export.
- Cross-cluster search/replication và remote clusters.
- Vendor, subprocessors và dịch vụ inference/enrichment bên ngoài.

Một cluster đặt đúng region vẫn có thể gửi dữ liệu ra ngoài qua snapshot repository, remote cluster hoặc log shipping. Lập data-flow diagram và kiểm tra endpoint đích.

### 10.2. Kiểm tra theo chu kỳ

Tổ chức nên định kỳ:

1. Review user, role, API keys và service accounts.
2. Xác nhận các field mới không vô tình thêm PII vào index đã mở cho analyst.
3. Kiểm tra pipeline vẫn được gắn với template/data stream mới.
4. Kiểm tra ILM/DLM/SLM policy và các index đang bị stuck.
5. Kiểm tra audit log shipping và quyền đọc audit archive.
6. Thử restore snapshot và kiểm chứng quy trình xóa sau restore.
7. Rà soát data residency, KMS keys, certificate expiry và secret rotation.

## 11. Thực hành tổng hợp: bảo vệ support events

Lab sử dụng cluster thử nghiệm và data stream riêng. Không gửi dữ liệu khách hàng thật vào ví dụ.

### Bước 1 — Tạo lifecycle policy

Tạo ILM policy ở mục 6.2 với retention 365 ngày sau rollover. Đảm bảo index template của data stream có cả default pipeline và lifecycle policy.

### Bước 2 — Tạo data stream và index một event mẫu

```http
PUT /_data_stream/logs-support-events-lab

POST /logs-support-events-lab/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "ticket_id": "ticket-lab-001",
  "tenant_id": "tenant-42",
  "customer": {
    "email": "demo@example.com"
  },
  "message": "Please contact demo@example.com from 203.0.113.10.",
  "status": "open"
}
```

Template cần khớp index pattern `logs-support-events-*`. Nếu template được cài trước data stream, default pipeline sẽ redact message và remove customer.email trước khi index. Dùng GET document để xác nhận `_source` đã được làm sạch.

### Bước 3 — Tạo role analyst

Tạo role chỉ đọc với FLS/DLS như mục 5. Đăng nhập bằng principal được gán role và kiểm tra:

- Document chỉ trả về cho tenant được phép.
- `customer.email` không xuất hiện trong `_source`.
- Message không còn email/IP gốc.
- Role không thể ghi hoặc update document.
- Các role khác không cấp quyền rộng hơn ngoài dự kiến.

### Bước 4 — Kiểm tra lifecycle

```http
GET /_ilm/policy/support-events-365d
GET /logs-support-events-lab/_ilm/explain
GET /_data_stream/logs-support-events-lab
```

Xác nhận backing index thực sự được quản lý bởi lifecycle policy. Nếu dùng data stream lifecycle thay ILM, kiểm tra effective retention qua lifecycle API tương ứng.

### Bước 5 — Kiểm tra audit và backup

Xác nhận audit logging đã được bật theo version/license của cluster và log được forward đến nơi lưu trữ bảo vệ. Kiểm tra SLM policy tạo snapshot ở repository đã đăng ký và snapshot retention không vượt yêu cầu được phê duyệt.

### Bước 6 — Mô phỏng yêu cầu xóa

Trong lab, dùng customer reference giả để chạy Delete by Query:

```http
POST /logs-support-events-lab/_delete_by_query?wait_for_completion=true
{
  "query": {
    "term": {
      "ticket_id": "ticket-lab-001"
    }
  }
}

GET /logs-support-events-lab/_search
{
  "query": {
    "term": {
      "ticket_id": "ticket-lab-001"
    }
  }
}
```

Xác nhận không còn document trong data stream, ghi lại response và kiểm tra snapshot retention. Nếu snapshot được tạo trước khi xóa, dữ liệu có thể vẫn còn trong snapshot cho đến khi snapshot hết hạn hoặc được xử lý theo chính sách backup.

### Bước 7 — Ghi bằng chứng

Tạo record kiểm thử gồm:

- Data stream và lifecycle policy áp dụng.
- Pipeline name/version và kết quả simulation.
- Role được tạo và test principal.
- Audit event liên quan đến thay đổi role/pipeline.
- Delete response và kết quả truy vấn xác minh.
- Snapshot ID và thời điểm hết hạn theo SLM.

Không đưa PII hoặc secret thật vào bằng chứng kiểm thử.

## 12. Troubleshooting

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| PII vẫn xuất hiện trong search result | Pipeline chỉ redact một field; raw copy còn ở `event.original`, nested field hoặc index cũ | Kiểm tra toàn bộ `_source`, pipeline order, template và backing indices. |
| Redact processor lỗi khi tạo pipeline | License không hỗ trợ hoặc Grok pattern không hợp lệ | Kiểm tra license, pattern và pipeline simulation; dùng app-side redaction nếu không có entitlement. |
| Pipeline chạy nhưng không redact field | Field không tồn tại/null, tên field sai hoặc processor bị điều kiện `if` bỏ qua | Kiểm tra input document, field path và verbose simulation. |
| Một số email/IP lọt qua | Pattern không bao phủ định dạng thực tế hoặc message nằm ở field khác | Mở rộng fixture, custom pattern và schema review; không giả định một pattern bao phủ mọi PII. |
| Analyst vẫn đọc được field nhạy cảm | Một role khác cấp quyền rộng, FLS đặt sai tên field hoặc multi-field chưa bị loại | Kiểm tra toàn bộ roles, field names, alias và multi-fields; test bằng principal thật. |
| DLS vẫn trả dữ liệu tenant khác | Một role khác không có DLS hoặc DLS query dùng field sai | Kiểm tra hợp quyền OR giữa roles, mapping và query; cân nhắc tách index theo tenant. |
| User bị giới hạn document nhưng vẫn suy luận được dữ liệu | Aggregations/statistics có thể tiết lộ thông tin tổng hợp | Hạn chế aggregation, dùng index tách biệt cho ranh giới bảo mật mạnh. |
| ILM không xóa index | Policy chưa gắn vào template/index, rollover chưa xảy ra hoặc phase action lỗi | Kiểm tra `_ilm/explain`, policy và lifecycle execution. |
| Data stream giữ dữ liệu lâu hơn mong đợi | Retention là minimum retention; lifecycle chạy nền hoặc effective retention bị global setting chi phối | Đọc lifecycle API, effective retention, generation time và poll/run status. |
| Xóa document nhưng dữ liệu còn trong backup | Snapshot được tạo trước thời điểm xóa | Kiểm tra SLM policy, snapshot repository và backup downstream. |
| Delete by Query còn document | Version conflict, failure hoặc query không bao phủ mọi index | Đọc response/task, kiểm tra query, rerun có kiểm soát và xác minh lại. |
| Audit log không có dữ liệu | Audit chưa bật, subscription không hỗ trợ hoặc log chưa được ship | Kiểm tra entitlement, setting trên từng node và monitoring/log forwarding. |
| Audit log chứa PII không mong muốn | Request body/metadata được log hoặc upstream ghi raw data | Rà soát audit event settings, lọc event và áp dụng retention/access riêng. |
| Snapshot retention không xóa snapshot thủ công | SLM retention chỉ áp dụng snapshot tạo bởi policy đó | Quản lý snapshot thủ công bằng quy trình riêng và kiểm tra repository inventory. |
| Secret xuất hiện trong file cấu hình/log | Secret được đặt ở cấu hình thường hoặc debug output | Chuyển sang keystore/secret manager, rotate secret đã lộ và rà soát log/history. |

### 12.1. Kiểm tra pipeline đang gắn vào data stream

```http
GET /_ingest/pipeline/support-pii-redaction-v1
GET /_index_template/support-events-template
GET /_data_stream/logs-support-events-lab
```

Kiểm tra template có đúng default pipeline, lifecycle policy và mapping. Các backing indices được tạo trước khi template thay đổi không tự động nhận lại mọi cấu hình mới; cần có kế hoạch migration/rollover phù hợp.

### 12.2. Kiểm tra trạng thái ILM

```http
GET /_ilm/status
GET /logs-support-events-lab/_ilm/explain
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

Đọc step/action hiện tại và lỗi của policy. Không xóa thủ công backing index đang được lifecycle quản lý để né một action bị lỗi.

### 12.3. Kiểm tra retention của data stream

```http
GET /_data_stream/logs-support-events-lab/_lifecycle
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

Đối chiếu data retention riêng của stream với global default/max retention. Nếu stream đang do ILM quản lý, kiểm tra ILM explain thay vì giả định data stream lifecycle đang điều khiển.

## 13. Checklist trước khi đưa vào production

### Data inventory và minimization

1. Đã lập danh sách PII, secrets và field nhạy cảm chưa?
2. Mỗi field có mục đích, owner và thời hạn lưu rõ ràng chưa?
3. Có thể loại field hoặc giảm độ chi tiết ngay từ nguồn không?
4. Raw payload có còn trong message, event.original, failure store hoặc downstream không?
5. Có tách raw/restricted data khỏi analytics data khi cần không?

### Redaction và tokenization

1. Pipeline đã được simulation với fixture thực tế chưa?
2. Pattern có bao phủ các định dạng được chấp nhận không?
3. Đã kiểm tra nested fields, null/missing và multi-field copies chưa?
4. License của redact processor đã được xác nhận chưa?
5. Không có cấu hình skip_if_unlicensed làm bỏ qua kiểm soát bắt buộc chứ?
6. Đã kiểm tra raw event không còn nằm ở field khác chưa?
7. Tokenization key/mapping có được quản lý ngoài document không?

### Access control

1. Role có đúng index/data stream patterns và privileges tối thiểu không?
2. FLS/DLS đã được test bằng principal thực tế chưa?
3. Đã kiểm tra quyền tổng hợp từ mọi role/API key chưa?
4. Multi-fields, aliases, aggregations và metadata có tạo đường truy cập ngoài dự kiến không?
5. Tài khoản FLS/DLS có chỉ thực hiện read operations không?
6. Tenant boundary có cần tách index/cluster thay vì chỉ DLS không?

### Retention, deletion và backup

1. ILM hoặc data stream lifecycle owner đã được xác định chưa?
2. Effective retention có khớp schedule đã phê duyệt không?
3. Late-arriving data, rollover và generation time đã được xem xét chưa?
4. Failure store, audit logs và snapshots có retention riêng chưa?
5. Delete request có truy vấn, response và verification evidence không?
6. SLM có quản lý snapshot do policy tạo và snapshot thủ công có quy trình riêng không?
7. Legal hold có quy trình đặt/gỡ và người phê duyệt không?
8. Restore test có kiểm tra lại retention và deletion obligations không?

### Security và audit

1. HTTP TLS và transport TLS/mTLS đã được kiểm tra chưa?
2. Encryption at rest đã phù hợp với deployment model chưa?
3. Secret có nằm trong keystore/KMS thay vì document hoặc log không?
4. API keys/service accounts có quyền tối thiểu và rotation không?
5. Audit logging đã được bật, ship và bảo vệ chưa?
6. Audit log có retention và quyền đọc riêng không?
7. Region, snapshot repository và downstream destinations có phù hợp data residency không?

## 14. Bài tập củng cố

1. **Data inventory:** phân loại 15 field của support event thành PII, secret, business data và operational metadata; nêu field nào không nên index.
2. **Redaction:** xây dựng pipeline redact email/IP trong message, remove email có cấu trúc và mô phỏng với ít nhất 8 fixture.
3. **Pattern coverage:** tạo test case cho email viết hoa, IPv4/IPv6, chuỗi Unicode, field thiếu và nhiều match; tìm trường hợp pattern bỏ sót.
4. **Pseudonymization:** thiết kế customer_ref dùng HMAC ở tầng ứng dụng; giải thích vì sao plain SHA-256 của email không đủ an toàn.
5. **FLS:** tạo role chỉ đọc ticket_id, timestamp, status và message; xác nhận email/phone không xuất hiện.
6. **DLS:** giới hạn analyst theo tenant_id; gán thêm một role rộng để quan sát cách quyền được hợp nhất và giải thích rủi ro.
7. **ILM:** tạo policy rollover/delete và kiểm tra min_age được tính từ rollover.
8. **Data stream lifecycle:** cấu hình data_retention, đọc effective_retention và giải thích vì sao xóa có thể diễn ra sau thời hạn tối thiểu.
9. **Snapshot retention:** tạo SLM policy, chụp snapshot trước khi xóa document và mô tả dữ liệu còn trong backup.
10. **Erasure workflow:** mô phỏng yêu cầu xóa customer_ref, lưu delete response, kiểm tra downstream và snapshot inventory.
11. **Audit:** bật audit logging trong môi trường có license phù hợp, forward log và tạo truy vấn điều tra một access_denied event.
12. **Compliance mapping:** xây dựng ma trận purpose, access, retention, erasure, residency và audit cho một data stream.

**Tiêu chí hoàn thành:** người học phân biệt được masking với access control, tạo được pipeline redact có kiểm thử, thiết lập FLS/DLS không mở rộng quyền ngoài ý muốn, cấu hình retention cho index/data stream/snapshot và mô tả được quy trình xóa có bằng chứng.

## 15. Tài liệu tham khảo chính thức

- [Elastic — Redact processor](https://www.elastic.co/docs/reference/ingest-processor/redact-processor)
- [Elastic — Controlling access at the document and field level](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level)
- [Elastic — Index lifecycle management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management)
- [Elastic — Index lifecycle management phases and actions](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/index-lifecycle)
- [Elastic — Setting retention for Elasticsearch data streams](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/tutorial-data-stream-retention)
- [Elastic — Data stream lifecycle settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/data-stream-lifecycle-settings)
- [Elastic — Delete documents API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-delete-by-query)
- [Elastic — Create, monitor and delete snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/create-snapshots)
- [Elastic — Encrypt your deployment data](https://www.elastic.co/docs/deploy-manage/security/data-security)
- [Elastic — Secure your settings](https://www.elastic.co/docs/deploy-manage/security/secure-settings)
- [Elastic — Enable audit logging](https://www.elastic.co/docs/deploy-manage/monitor/stack-audit-logging/enabling-audit-logs)
- [Elastic — Elasticsearch audit events](https://www.elastic.co/docs/reference/elasticsearch/elasticsearch-audit-events)

Các cơ chế và API trong bài phụ thuộc version, deployment type và subscription. Quy định pháp lý cũng thay đổi theo jurisdiction và ngành. Hãy xác nhận tài liệu đúng version, chính sách của tổ chức và nghĩa vụ được bộ phận pháp chế/privacy xác nhận trước khi áp dụng retention hoặc deletion trên dữ liệu thật.
