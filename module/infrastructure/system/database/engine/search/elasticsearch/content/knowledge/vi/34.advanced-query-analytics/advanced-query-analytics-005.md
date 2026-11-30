# EQL cho chuỗi sự kiện và điều kiện sử dụng phù hợp

Elasticsearch Query DSL phù hợp với việc tìm document theo điều kiện, lọc dữ liệu, xếp hạng và tổng hợp. Tuy nhiên, nhiều bài toán bảo mật và vận hành không chỉ hỏi “event nào khớp điều kiện?” mà cần hỏi “những event nào xảy ra theo một trình tự nhất định trong cùng một tiến trình, người dùng hoặc máy chủ?”. **Event Query Language (EQL)** được thiết kế cho kiểu truy vấn theo sự kiện và chuỗi sự kiện có thứ tự.

Ví dụ, hệ thống giám sát có thể cần phát hiện một tài khoản đăng nhập thất bại nhiều lần rồi đăng nhập thành công, hoặc một tiến trình chạy PowerShell rồi mở kết nối mạng ra ngoài. EQL biểu diễn các mẫu này trực tiếp bằng event category, điều kiện và sequence. Để dùng EQL hiệu quả, cần chuẩn hóa timestamp, event category và các khóa liên kết; giới hạn khoảng thời gian; đồng thời hiểu khi nào EQL phù hợp hơn Query DSL, ES|QL hoặc aggregation.

## 1. EQL giải quyết bài toán gì?

EQL là ngôn ngữ truy vấn hướng sự kiện. Nó hỗ trợ hai dạng chính:

- **Event query:** tìm các event thuộc một category và thỏa điều kiện.
- **Sequence query:** tìm một chuỗi event xảy ra theo thứ tự, thường trong cùng một thực thể được liên kết bằng các trường khóa và trong một khoảng thời gian tối đa.

Query DSL vẫn có thể lọc event theo field, nhưng việc biểu diễn nhiều bước có thứ tự, cùng khóa tương quan và giới hạn thời gian thường trở nên phức tạp. EQL đưa các bước đó thành từng biểu thức event trong một sequence.

| Nhu cầu | Công cụ phù hợp thường gặp | Lý do |
|---|---|---|
| Lọc document theo field, range, bool hoặc nested condition | Query DSL | Diễn đạt điều kiện document linh hoạt |
| Tìm event đơn lẻ theo category và điều kiện | EQL event query hoặc Query DSL | EQL tiện khi dữ liệu là event có category rõ ràng |
| Tìm nhiều event xảy ra theo thứ tự và cùng khóa liên kết | EQL sequence | Có cú pháp trực tiếp cho chuỗi, join key và `maxspan` |
| Đếm, nhóm, tính tổng, percentile hoặc phân tích phân phối | Aggregations hoặc ES&#124;QL | Tập trung vào phép tổng hợp và phân tích dữ liệu |
| Biến đổi dữ liệu theo pipeline, tính toán cột và trình bày bảng | ES|QL | Phù hợp luồng xử lý và phân tích dạng bảng |
| Tìm kiếm văn bản liên quan và xếp hạng kết quả | Query DSL / full-text search | Có scoring, analyzer và các query chuyên dụng |

EQL đặc biệt hữu ích với dữ liệu telemetry, endpoint, authentication, network, process, file và audit event. Nó không phải ngôn ngữ thay thế mọi truy vấn Elasticsearch.

## 2. Mô hình dữ liệu cần chuẩn bị

EQL hoạt động tốt khi event được lập chỉ mục theo một schema nhất quán. Các field quan trọng gồm:

| Field | Mapping gợi ý | Vai trò |
|---|---|---|
| `@timestamp` | `date` hoặc `date_nanos` | Xác định thứ tự thời gian của event |
| `event.category` | `keyword` | Xác định loại event như `process`, `network`, `authentication` |
| `event.type` | `keyword` | Phân biệt hành động như `start`, `end`, `connection`, `creation` |
| `host.id` | `keyword` | Liên kết event thuộc cùng một máy chủ |
| `user.id` | `keyword` | Liên kết event thuộc cùng một danh tính |
| `process.entity_id` | `keyword` | Liên kết hoạt động của cùng một tiến trình |
| `process.name` | `keyword` | Tên tiến trình dùng trong điều kiện |
| `network.direction` | `keyword` | Hướng kết nối mạng |
| `destination.port` | `integer` hoặc `long` | Cổng đích dùng trong điều kiện số |

EQL mặc định dùng `@timestamp` làm timestamp field và `event.category` làm event category field. Có thể chỉ định field khác trong request nếu dữ liệu không theo các tên mặc định. Timestamp field cần có kiểu thời gian phù hợp; event category và các field so sánh/liên kết cần mapping có thể truy vấn hiệu quả, thường là `keyword` hoặc kiểu số phù hợp.

Ví dụ mapping tối giản cho event process và network:

```http
PUT endpoint-events
{
  "mappings": {
    "properties": {
      "@timestamp": { "type": "date" },
      "event": {
        "properties": {
          "category": { "type": "keyword" },
          "type": { "type": "keyword" },
          "outcome": { "type": "keyword" }
        }
      },
      "host": {
        "properties": {
          "id": { "type": "keyword" }
        }
      },
      "user": {
        "properties": {
          "id": { "type": "keyword" }
        }
      },
      "process": {
        "properties": {
          "entity_id": { "type": "keyword" },
          "name": { "type": "keyword" },
          "command_line": { "type": "wildcard" }
        }
      },
      "network": {
        "properties": {
          "direction": { "type": "keyword" }
        }
      },
      "destination": {
        "properties": {
          "port": { "type": "integer" },
          "ip": { "type": "ip" }
        }
      }
    }
  }
}
```

Mapping trên chỉ là ví dụ minh họa. Cần chọn field theo event schema thực tế và xác định mapping trước khi ingest dữ liệu lớn. Không nên để các field dùng làm join key hoặc category bị ánh xạ thành `text` thuần nếu cần so sánh chính xác.

### Ví dụ event document

Một process start event có thể có dạng:

```json
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "event": {
    "category": "process",
    "type": "start"
  },
  "host": { "id": "host-01" },
  "user": { "id": "user-42" },
  "process": {
    "entity_id": "proc-9001",
    "name": "powershell.exe",
    "command_line": "powershell.exe -NoProfile"
  }
}
```

Network event liên quan đến cùng process cần mang cùng `host.id` và `process.entity_id`:

```json
{
  "@timestamp": "2026-11-29T10:02:15Z",
  "event": {
    "category": "network",
    "type": "connection"
  },
  "host": { "id": "host-01" },
  "user": { "id": "user-42" },
  "process": { "entity_id": "proc-9001" },
  "network": { "direction": "outgoing" },
  "destination": {
    "ip": "203.0.113.25",
    "port": 443
  }
}
```

Giá trị `process.entity_id` là khóa liên kết của process trong ví dụ. Nếu producer không gửi cùng khóa ở cả hai loại event, sequence không thể tương quan chính xác chỉ bằng field đó. Hãy thiết kế event enrichment để bổ sung join key ngay khi ingest.

## 3. Cấu trúc cú pháp EQL

Một event query có dạng:

```text
<event_category> where <condition>
```

Ví dụ:

```text
process where process.name == "powershell.exe"
```

`process` là event category; `where` mở đầu điều kiện. Điều kiện có thể kết hợp so sánh, logic, tập giá trị và pattern phù hợp với EQL.

Một sequence query có dạng khái quát:

```text
sequence by <join_field_1>, <join_field_2> with maxspan=<duration>
  [<event_category_1> where <condition_1>]
  [<event_category_2> where <condition_2>]
```

Mỗi biểu thức trong dấu ngoặc vuông mô tả một bước của chuỗi. Thứ tự các biểu thức là thứ tự event cần tìm. `by` khai báo khóa liên kết giữa các event; `with maxspan` giới hạn khoảng thời gian từ bước đầu đến bước cuối.

### Toán tử thường dùng

| Nhóm | Ví dụ | Ý nghĩa |
|---|---|---|
| So sánh | `==`, `!=`, `>`, `>=`, `<`, `<=` | So sánh giá trị field |
| Logic | `and`, `or`, `not` | Kết hợp hoặc phủ định điều kiện |
| Tập giá trị | `in (...)`, `not in (...)` | Kiểm tra giá trị thuộc tập |
| Wildcard | `:` | So khớp pattern có wildcard |
| Nhóm điều kiện | `(condition_a or condition_b)` | Điều khiển thứ tự ưu tiên logic |

Ví dụ:

```text
process where process.name in ("powershell.exe", "cmd.exe")
```

```text
process where process.name : "power*" and process.command_line : "*EncodedCommand*"
```

Wildcard cần được dùng có chọn lọc vì pattern rộng có thể làm tăng lượng dữ liệu cần kiểm tra. Kiểu dữ liệu của field cũng phải phù hợp với toán tử; không so sánh chuỗi như số hoặc dùng field không có mapping tương thích.

## 4. Gọi EQL Search API

EQL được thực thi qua EQL Search API, thường có endpoint:

```http
POST endpoint-events/_eql/search
{
  "query": "process where process.name == \"powershell.exe\""
}
```

Request có thể giới hạn thời gian và dữ liệu bằng `filter` dạng Query DSL:

```http
POST endpoint-events/_eql/search
{
  "query": "process where process.name == \"powershell.exe\"",
  "filter": {
    "range": {
      "@timestamp": {
        "gte": "now-1h",
        "lte": "now"
      }
    }
  },
  "size": 100
}
```

`filter` giới hạn phạm vi event trước khi đánh giá điều kiện EQL. Đây là cách hữu ích để giảm lượng dữ liệu cần xem xét, nhất là khi index chứa event trong thời gian dài.

Một số tham số quan trọng:

| Tham số | Vai trò | Lưu ý |
|---|---|---|
| `query` | Biểu thức EQL bắt buộc | Chứa event query hoặc sequence query |
| `filter` | Query DSL filter áp dụng thêm | Dùng range, term hoặc điều kiện giới hạn index/time |
| `timestamp_field` | Field thời gian dùng để sắp xếp event | Mặc định thường là `@timestamp` |
| `event_category_field` | Field xác định event category | Mặc định thường là `event.category` |
| `tiebreaker_field` | Field phụ để xác định thứ tự khi timestamp trùng | Chọn field có thứ tự ổn định, phù hợp dữ liệu |
| `size` | Số event/sequence tối đa trả về | Chọn theo mục đích điều tra và kích thước response |
| `fetch_size` | Số event được lấy theo từng batch nội bộ | Có thể ảnh hưởng chi phí xử lý sequence dài |

Tên tham số và hành vi chi tiết cần đối chiếu với phiên bản Elasticsearch đang chạy. Với event có timestamp trùng nhau, nên cung cấp tiebreaker field ổn định nếu thứ tự giữa các event cùng thời điểm có ý nghĩa nghiệp vụ.

## 5. Event query: tìm một loại sự kiện

Event query phù hợp khi cần phát hiện event đơn lẻ, ví dụ tiến trình đáng ngờ hoặc đăng nhập thất bại:

```http
POST endpoint-events/_eql/search
{
  "query": "process where process.name == \"powershell.exe\" and process.command_line : \"*EncodedCommand*\"",
  "filter": {
    "range": {
      "@timestamp": {
        "gte": "now-24h"
      }
    }
  },
  "size": 100
}
```

Truy vấn trên tìm process event có tên PowerShell và command line chứa pattern `EncodedCommand` trong 24 giờ gần nhất. Khi chỉ cần lọc document đơn giản, Query DSL có thể diễn đạt tương đương; EQL có lợi thế khi event category và quy tắc phát hiện sẽ mở rộng thành sequence.

Một ví dụ event query khác:

```http
POST auth-events/_eql/search
{
  "query": "authentication where event.outcome == \"failure\" and user.name == \"admin\"",
  "filter": {
    "range": {
      "@timestamp": {
        "gte": "now-30m"
      }
    }
  }
}
```

Truy vấn này tìm các event authentication thất bại của user `admin`. Nó chưa phát hiện chuỗi nhiều lần thất bại rồi thành công; bài toán đó phù hợp với sequence query.

## 6. Sequence query: tìm event theo trình tự

Sequence query mô tả nhiều event phải xuất hiện theo thứ tự. Ví dụ, một tiến trình PowerShell khởi chạy rồi mở kết nối mạng outbound đến cổng 443 trong vòng năm phút:

```http
POST endpoint-events/_eql/search
{
  "query": "sequence by host.id, process.entity_id with maxspan=5m [process where event.type == \"start\" and process.name == \"powershell.exe\"] [network where event.type == \"connection\" and network.direction == \"outgoing\" and destination.port == 443]",
  "filter": {
    "range": {
      "@timestamp": {
        "gte": "now-1h"
      }
    }
  },
  "size": 100
}
```

Đọc truy vấn theo từng phần:

1. `sequence` yêu cầu tìm một chuỗi event thay vì event đơn lẻ.
2. `by host.id, process.entity_id` liên kết các event cùng máy chủ và cùng process.
3. `with maxspan=5m` giới hạn thời gian giữa event đầu và cuối tối đa năm phút.
4. Bước đầu tìm process start có tên `powershell.exe`.
5. Bước tiếp theo tìm network connection outbound của cùng process đến cổng 443.

Thứ tự các bước trong query là thứ tự cần tìm. Nếu network event xảy ra trước process start, nó không tạo thành sequence này. Nếu event thứ hai xảy ra sau hơn năm phút, nó không thuộc sequence có `maxspan=5m`.

### Ví dụ: đăng nhập thất bại rồi thành công

Một hệ thống xác thực có thể cần phát hiện cùng user thất bại trước, sau đó đăng nhập thành công trong vòng mười phút:

```http
POST auth-events/_eql/search
{
  "query": "sequence by user.id with maxspan=10m [authentication where event.outcome == \"failure\"] [authentication where event.outcome == \"success\"]",
  "filter": {
    "range": {
      "@timestamp": {
        "gte": "now-1h"
      }
    }
  },
  "size": 100
}
```

Sequence này chỉ liên kết event có cùng `user.id`. Nếu dữ liệu có nhiều realm hoặc nhiều hệ thống identity, có thể cần thêm khóa như tenant hoặc authentication provider để tránh ghép event của hai danh tính khác nhau.

### Join key quyết định chất lượng tương quan

Chọn khóa quá rộng như chỉ `host.name` có thể ghép nhiều tiến trình khác nhau trên cùng máy. Chọn khóa quá hẹp hoặc không ổn định có thể làm mất các sequence hợp lệ. Một số gợi ý:

- Process sequence: ưu tiên `process.entity_id` kết hợp `host.id`.
- User activity: dùng `user.id`, có thể kết hợp `host.id`, `tenant.id` hoặc `source.ip` tùy bài toán.
- Network event: dùng process identity hoặc session/connection ID nếu producer cung cấp.
- Distributed trace: dùng `trace.id` hoặc correlation ID nhất quán giữa các event.

Mỗi field dùng trong `by` phải có mặt và mang cùng ngữ nghĩa ở các event category tham gia sequence. Nếu một loại event không có khóa đó, sequence có thể không được liên kết như mong muốn.

## 7. Đọc kết quả EQL

Kết quả EQL khác cấu trúc kết quả `_search` thông thường. Với event query, response chứa các event khớp; với sequence query, response nhóm các event theo từng sequence và có thể cung cấp join key.

Ví dụ response rút gọn của sequence:

```json
{
  "took": 18,
  "timed_out": false,
  "hits": {
    "total": {
      "value": 1,
      "relation": "eq"
    },
    "sequences": [
      {
        "join_keys": ["host-01", "proc-9001"],
        "events": [
          {
            "_index": "endpoint-events-2026.11.29",
            "_id": "event-1",
            "_source": {
              "event": { "category": "process", "type": "start" }
            }
          },
          {
            "_index": "endpoint-events-2026.11.29",
            "_id": "event-2",
            "_source": {
              "event": { "category": "network", "type": "connection" }
            }
          }
        ]
      }
    ]
  }
}
```

Đây là response minh họa để giải thích cấu trúc; trường và metadata cụ thể có thể thay đổi theo phiên bản. Khi xử lý response trong ứng dụng, cần kiểm tra `timed_out`, tổng số kết quả và dữ liệu event thực tế. Không chỉ dựa vào số sequence để suy ra mức độ nghiêm trọng; cần xem đầy đủ các event và context liên quan.

## 8. Phạm vi thời gian và thứ tự event

EQL dựa vào timestamp để xác định thứ tự. Nếu producer gửi event trễ hoặc timestamp không đồng bộ, chuỗi có thể không được phát hiện như mong đợi.

Các vấn đề cần xử lý:

- Đồng bộ clock giữa host/agent/service bằng NTP hoặc cơ chế tương đương.
- Chuẩn hóa timezone và lưu timestamp theo định dạng thống nhất.
- Phân biệt thời điểm event xảy ra với thời điểm event được ingest vào Elasticsearch.
- Cân nhắc late-arriving events khi đặt lịch chạy detection.
- Dùng `tiebreaker_field` nếu nhiều event có cùng timestamp và thứ tự của chúng cần xác định ổn định.
- Chọn `maxspan` đủ bao phủ hành vi thực tế nhưng không quá rộng.

`maxspan` kiểm soát khoảng thời gian của một sequence; `filter` kiểm soát phạm vi dữ liệu được xét. Hai điều kiện này phục vụ mục đích khác nhau và nên được dùng cùng nhau trong truy vấn production.

Nếu hệ thống cần xử lý event đến muộn, cần xác định detection window và lịch chạy lặp có overlap phù hợp. Nếu chỉ truy vấn `now-5m` mỗi năm phút mà event có thể đến muộn mười phút, có thể bỏ lỡ chuỗi nếu không có cơ chế đọc bù.

## 9. Tối ưu hiệu năng EQL

Sequence query thường tốn kém hơn event query vì Elasticsearch phải tìm và liên kết nhiều event theo thời gian. Có thể giảm chi phí bằng cách:

1. **Giới hạn index pattern:** chỉ truy vấn data stream/index chứa loại event cần thiết.
2. **Đặt time filter:** giới hạn cửa sổ thời gian bằng `filter` range.
3. **Chọn join key hợp lý:** khóa phải có ngữ nghĩa rõ, ổn định và có mapping hiệu quả.
4. **Giảm điều kiện rộng:** tránh wildcard quá tổng quát hoặc pattern không cần thiết.
5. **Giới hạn `maxspan`:** không mở rộng cửa sổ thời gian vượt yêu cầu phát hiện.
6. **Chọn `size` phù hợp:** không lấy hàng nghìn sequence nếu dashboard chỉ cần một lượng nhỏ kết quả.
7. **Theo dõi query latency:** kiểm tra CPU, search thread pool, shard fan-out và thời gian xử lý remote/local nếu truy vấn nhiều index.
8. **Chuẩn hóa mapping:** tránh field conflict giữa các backing index hoặc index pattern.

Ví dụ truy vấn giới hạn theo thời gian, category và host:

```http
POST endpoint-events-*/_eql/search
{
  "query": "sequence by host.id, process.entity_id with maxspan=3m [process where process.name == \"powershell.exe\"] [network where network.direction == \"outgoing\" and destination.port in (80, 443)]",
  "filter": {
    "bool": {
      "filter": [
        { "range": { "@timestamp": { "gte": "now-30m" } } },
        { "term": { "host.id": "host-01" } }
      ]
    }
  },
  "size": 50
}
```

Trong thực tế, filter theo host chỉ phù hợp khi điều tra một host cụ thể; detection toàn fleet nên dùng phạm vi index/time phù hợp thay vì hard-code một host.

## 10. EQL và các công cụ phân tích khác

| Tiêu chí | EQL | Query DSL | ES&#124;QL | Aggregations |
|---|---|---|---|---|
| Đơn vị tư duy | Event và sequence | Document và điều kiện | Luồng dữ liệu dạng bảng | Nhóm document và metric |
| Trình tự thời gian | Có sequence theo thứ tự và `maxspan` | Không có cú pháp sequence chuyên biệt | Có các phép xử lý bảng; cách biểu đạt khác | Không chuyên cho chuỗi event |
| Lọc document | Có | Rất linh hoạt | Có qua pipeline | Thường kết hợp query/filter |
| Tổng hợp số liệu | Không phải mục tiêu chính | Dùng aggregation API kèm query | Có phép tổng hợp trong pipeline | Mục tiêu chính |
| Tìm mẫu hành vi nhiều bước | Phù hợp | Có thể phức tạp khi tự kết hợp nhiều điều kiện | Có thể xử lý một số luồng nhưng khác mô hình | Không phù hợp bằng EQL |

Chọn EQL khi câu hỏi nghiệp vụ mô tả một chuỗi event có thứ tự và có khóa tương quan. Chọn Query DSL khi cần điều kiện tìm document hoặc scoring phức tạp. Chọn ES|QL/aggregations khi cần biến đổi, nhóm và tính toán trên tập dữ liệu.

## 11. Giới hạn và điều kiện sử dụng phù hợp

EQL phù hợp khi dữ liệu có cấu trúc event, timestamp tin cậy, event category rõ ràng và khóa tương quan nhất quán. Nó đặc biệt có giá trị trong detection rule, threat hunting, audit trail và phân tích hành vi nhiều bước.

EQL có thể không phải lựa chọn tốt nhất trong các trường hợp sau:

- Dữ liệu không có timestamp đáng tin cậy hoặc event category không được chuẩn hóa.
- Cần tính tổng, trung bình, percentile, cardinality hoặc phân nhóm lớn; dùng aggregation hoặc ES|QL.
- Cần xếp hạng văn bản theo relevance; dùng full-text Query DSL.
- Chỉ cần lọc một document đơn giản; Query DSL có thể ngắn gọn và quen thuộc hơn.
- Sequence cần liên kết qua field không ổn định hoặc không có ở mọi event; cần cải thiện schema/enrichment trước.
- Cửa sổ thời gian rất rộng, pattern quá tổng quát hoặc index pattern bao phủ quá nhiều dữ liệu; cần thiết kế lại detection để tránh tải lớn.

EQL cũng không tự xác định event nào “độc hại”. Nó tìm các mẫu theo điều kiện đã khai báo. Detection rule cần được kiểm chứng với dữ liệu thật, đánh giá false positive/false negative và bổ sung context trước khi tạo cảnh báo tự động.

## 12. Quy trình xây dựng một EQL detection

Một quy trình thực tế có thể gồm:

1. **Mô tả hành vi:** viết quy tắc bằng ngôn ngữ nghiệp vụ, ví dụ “cùng user thất bại đăng nhập rồi thành công trong 10 phút”.
2. **Xác định event category:** chọn event cần dùng và kiểm tra producer có gửi đủ category/type không.
3. **Chọn join key:** xác định `user.id`, `host.id`, `process.entity_id` hoặc correlation ID có mặt trong các event liên quan.
4. **Xác định thứ tự và thời gian:** quyết định event nào phải xảy ra trước, `maxspan` bao lâu.
5. **Viết event condition:** kiểm tra từng bước riêng bằng event query trước khi ghép thành sequence.
6. **Giới hạn phạm vi:** đặt index pattern và time filter.
7. **Chạy thử và xem event:** kiểm tra join key, timestamp, thứ tự và kết quả thực tế.
8. **Đánh giá chất lượng:** đo false positive/false negative, kiểm tra dữ liệu đến muộn và các trường hợp thiếu field.
9. **Tích hợp cảnh báo:** chỉ tạo alert sau khi detection được kiểm chứng và có hướng xử lý rõ ràng.
10. **Theo dõi hiệu năng:** giám sát latency, search thread pool, CPU và số event được quét.

## 13. Lỗi thường gặp khi viết EQL

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có sequence dù từng event tồn tại | Join key không giống nhau giữa event categories | Lấy từng event, so sánh `host.id`, `user.id`, `process.entity_id` |
| Event đơn lẻ không được trả về | `event.category` không khớp category trong query | Kiểm tra mapping và giá trị category thực tế |
| Sequence bị bỏ lỡ | Timestamp sai, event đến muộn hoặc `maxspan` quá ngắn | So sánh timestamp event và thời điểm ingest |
| Ghép nhầm event của nhiều thực thể | Join key quá rộng, ví dụ chỉ dùng `host.id` | Thêm khóa cụ thể như process/session/trace ID |
| Truy vấn chậm | Index pattern/time range rộng, wildcard nặng hoặc sequence phức tạp | Giới hạn phạm vi và đo query latency |
| Lỗi mapping hoặc field type | Field là `text`, kiểu số không thống nhất hoặc field thiếu | Kiểm tra mapping trên toàn bộ index pattern |
| Kết quả không ổn định khi timestamp trùng | Không có thứ tự phụ ổn định | Cân nhắc `tiebreaker_field` phù hợp |

## 14. Checklist trước khi đưa EQL vào production

- [ ] Event schema có `@timestamp` hoặc timestamp field tương đương với mapping thời gian đúng.
- [ ] Event category field có mapping keyword và giá trị nhất quán.
- [ ] Join key có mặt trong các event category cần liên kết và mang cùng ngữ nghĩa.
- [ ] Từng event condition đã được kiểm tra riêng trước khi ghép sequence.
- [ ] `maxspan` và time filter phù hợp với hành vi cần phát hiện.
- [ ] Index pattern chỉ bao phủ dữ liệu cần thiết.
- [ ] Mapping giữa các index/backing index không xung đột.
- [ ] Kết quả đã được kiểm tra với event thật, bao gồm event đến muộn và field thiếu.
- [ ] Đã đánh giá false positive, false negative và cách xử lý alert.
- [ ] Đã đo latency, CPU và search thread pool dưới tải thực tế.

EQL giúp biểu diễn trực tiếp các mẫu hành vi gồm nhiều event có thứ tự, liên kết bằng khóa và giới hạn trong một khoảng thời gian. Chất lượng kết quả phụ thuộc chủ yếu vào event schema, timestamp và join key. Khi các yếu tố đó được chuẩn hóa, EQL là công cụ phù hợp cho phát hiện chuỗi hành vi và điều tra sự kiện; còn truy vấn document tổng quát, phân tích bảng và thống kê vẫn nên dùng Query DSL, ES|QL hoặc aggregations theo đúng mục tiêu.
