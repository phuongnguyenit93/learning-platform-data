# Grok, Dissect, Split và xử lý dữ liệu dạng chuỗi

## Mục tiêu bài học

Trong chương **Ingest pipeline** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, dữ liệu đưa vào Elasticsearch thường đến từ log ứng dụng, access log, event stream, file CSV hoặc hệ thống tích hợp. Dữ liệu ban đầu có thể chỉ là một chuỗi dài, trong khi truy vấn và aggregation cần các field riêng như IP, HTTP method, status code, thời gian, service, tag hoặc duration.

Ingest pipeline cho phép xử lý document ngay trong luồng index. Ba processor thường gặp khi tách chuỗi là:

- **Grok:** phân tích chuỗi theo pattern dựa trên regular expression và named capture.
- **Dissect:** tách chuỗi theo delimiter cố định, không dùng regex.
- **Split:** chia một chuỗi thành mảng theo separator là regular expression.

Sau khi tách, các processor như lowercase, uppercase, trim, gsub, convert, date, rename, remove và set giúp chuẩn hóa dữ liệu để mapping và truy vấn hoạt động đúng.

Sau bài học, bạn có thể:

1. Giải thích ingest pipeline và thứ tự thực thi processor.
2. Chọn Grok, Dissect hoặc Split theo cấu trúc dữ liệu.
3. Viết Grok pattern với built-in pattern, named capture và custom pattern.
4. Tách log có delimiter ổn định bằng Dissect.
5. Chia danh sách chuỗi thành array bằng Split.
6. Chuẩn hóa chữ hoa/thường, khoảng trắng và ký tự không mong muốn.
7. Chuyển kiểu dữ liệu và parse timestamp sau khi tách chuỗi.
8. Xử lý field thiếu, parse failure và lỗi ở từng processor.
9. Kiểm thử pipeline bằng _simulate trước khi index dữ liệu.
10. Thiết kế pipeline dễ bảo trì, quan sát và tích hợp với Java/Spring Data Elasticsearch.

Các ví dụ dùng Elasticsearch REST API trong Kibana Dev Tools. Một số option có thể khác theo phiên bản Elasticsearch; hãy kiểm tra API reference của đúng phiên bản cluster trước khi triển khai.

## 1. Ingest pipeline và xử lý chuỗi

### 1.1. Vấn đề của dữ liệu dạng chuỗi

Một access log có thể chỉ là một field:

```text
203.0.113.10 - - [29/Nov/2026:09:30:00 +0700] "GET /products/42 HTTP/1.1" 200 1536
```

Nếu lưu nguyên chuỗi vào field message, Elasticsearch vẫn có thể tìm kiếm toàn văn, nhưng các câu hỏi vận hành sẽ khó hơn:

- Có bao nhiêu request trả HTTP 500?
- IP nào tạo nhiều request nhất?
- Endpoint nào có response lớn?
- Request mất bao nhiêu thời gian?
- Lưu lượng phân bố theo phút hoặc giờ thế nào?

Để trả lời, cần tách các phần thành field có kiểu dữ liệu phù hợp, ví dụ client.ip, http.request.method, url.path, http.response.status_code, http.response.body.bytes và @timestamp.

### 1.2. Ingest pipeline là gì?

Ingest pipeline là một chuỗi processor được Elasticsearch thực thi trên document trước khi document được index. Mỗi processor nhận document hiện tại, đọc hoặc thay đổi field rồi chuyển kết quả cho processor kế tiếp.

```mermaid
flowchart LR
    A["Document đầu vào"] --> B["Processor 1"]
    B --> C["Processor 2"]
    C --> D["Processor 3"]
    D --> E["Mapping và index"]
    B -. "lỗi" .-> F["on_failure"]
    C -. "lỗi" .-> G["on_failure"]
```

Pipeline có thể được chỉ định trong request index, đặt làm index.default_pipeline hoặc index.final_pipeline trong settings. Default pipeline được dùng khi request không chỉ định pipeline khác. Final pipeline được thực thi như bước cuối theo cấu hình index.

Pipeline xử lý dữ liệu ingest. Nó không phải query-time analyzer và không tự chạy lại trên những document đã index từ trước.

### 1.3. Processor chạy theo thứ tự

Ví dụ chuỗi:

1. Tách message thành các field.
2. Chuẩn hóa log.level.
3. Chuyển status từ chuỗi thành integer.
4. Parse event_time thành @timestamp.
5. Tách tags_csv thành mảng.
6. Loại field tạm không cần lưu.

Thứ tự quan trọng. Nếu convert chạy trước khi tách status, field có thể chưa tồn tại. Nếu split chạy trước khi chuẩn hóa delimiter, mảng có thể chứa phần tử không mong muốn.

### 1.4. Ingest pipeline và analyzer khác nhau thế nào?

| Cơ chế | Thời điểm | Mục tiêu |
|---|---|---|
| Ingest pipeline | Trước khi index document | Tạo/sửa field, parse chuỗi, chuẩn hóa dữ liệu |
| Analyzer | Khi index text hoặc phân tích query | Tokenize, lowercase, stemming, stop words |
| Query DSL | Khi tìm kiếm | Lọc, so khớp, xếp hạng document |

Grok/Dissect/Split tạo ra field mới hoặc biến đổi giá trị. Analyzer xử lý token bên trong field text. Hai cơ chế có thể bổ sung cho nhau nhưng không thay thế nhau.

## 2. Chọn Grok, Dissect hay Split

### 2.1. Grok: pattern linh hoạt

Grok phù hợp khi chuỗi có cấu trúc nhưng các phần có độ dài hoặc nội dung thay đổi. Nó dùng regular expression thông qua các pattern đặt tên.

Ví dụ:

```text
203.0.113.10 - - [29/Nov/2026:09:30:00 +0700] "GET /products/42 HTTP/1.1" 200 1536
```

IP, timestamp, method, path và status có hình dạng khác nhau. Grok có thể mô tả từng thành phần bằng pattern như IP, HTTPDATE, WORD, NOTSPACE và NUMBER.

Ưu điểm:
- Phù hợp log có cấu trúc bán cố định.
- Có built-in patterns cho IP, date, number, HTTP và nhiều dạng phổ biến.
- Có thể tạo custom pattern cho format nội bộ.
- Có thể chuyển kiểu dữ liệu ngay trong named capture.

Đánh đổi:
- Regex phức tạp khó đọc và bảo trì.
- Pattern có thể tốn CPU nếu quá rộng hoặc có backtracking lớn.
- Cần kiểm thử trên dữ liệu thật và các biến thể.

### 2.2. Dissect: delimiter cố định

Dissect phù hợp khi chuỗi có delimiter ổn định và thứ tự trường không thay đổi.

Ví dụ:

```text
2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully
```

Có thể tách bằng pattern:

```text
%{event_time} %{log_level} %{service_name} %{status} %{duration_ms} %{detail}
```

Mỗi khoảng trắng đóng vai trò delimiter. Phần cuối detail nhận nội dung còn lại sau delimiter trước nó. Dissect không cần regex để nhận diện kiểu IP, timestamp hay number; nó chỉ tách các phần theo mẫu và giữ chúng dưới dạng chuỗi để processor tiếp theo chuyển kiểu.

Ưu điểm:
- Nhanh và dễ đọc với format delimiter ổn định.
- Ít phức tạp hơn regex.
- Thích hợp log do hệ thống nội bộ kiểm soát.

Đánh đổi:
- Nhạy với delimiter và thứ tự trường.
- Không phù hợp khi cấu trúc thay đổi nhiều hoặc field có delimiter không escape.
- Không tự nhận diện kiểu dữ liệu.

### 2.3. Split: một chuỗi thành array

Split phù hợp khi một field chứa danh sách được phân cách bằng dấu phẩy, dấu chấm phẩy hoặc separator khác.

Ví dụ:

```text
Elasticsearch, Search, Database
```

Split có thể biến chuỗi thành array:

```json
{
  "tags": [
    "Elasticsearch",
    " Search",
    " Database"
  ]
}
```

Nếu có khoảng trắng quanh phần tử, kết hợp trim hoặc foreach để chuẩn hóa chúng.

### 2.4. Bảng lựa chọn

| Tình huống | Processor nên thử | Lý do |
|---|---|---|
| Apache/Nginx log có cấu trúc nhưng biến thể | Grok | Pattern nhận diện nhiều định dạng |
| Log nội bộ có delimiter và thứ tự cố định | Dissect | Tách theo delimiter, không cần regex |
| Danh sách tag phân cách bằng dấu phẩy | Split | Tạo array trực tiếp |
| Chuỗi hỗn hợp có một phần regex và một phần delimiter | Kết hợp processor | Dùng đúng công cụ cho từng bước |
| Chỉ cần đổi chữ hoa/thường | lowercase/uppercase | Không cần parser |
| Chỉ cần loại khoảng trắng đầu/cuối | trim | Chuẩn hóa chuỗi đơn giản |

Không có yêu cầu phải dùng cả ba processor trong cùng pipeline. Chọn parser theo cấu trúc đầu vào; có thể ghép chúng nếu mỗi processor xử lý một phần khác nhau của document.

## 3. Grok processor

### 3.1. Cấu trúc cấu hình

Một Grok processor cơ bản:

```json
{
  "grok": {
    "field": "message",
    "patterns": [
      "%{IP:client.ip} %{WORD:method}"
    ]
  }
}
```

Các thành phần:
- field: field chứa chuỗi cần parse.
- patterns: danh sách pattern thử theo thứ tự.
- pattern_definitions: custom pattern do ứng dụng định nghĩa.
- ignore_missing: bỏ qua nếu field không tồn tại hoặc null.
- trace_match: thêm thông tin pattern đã match để hỗ trợ debug.
- on_failure: danh sách processor xử lý khi Grok thất bại.

Mỗi pattern thường dùng cú pháp %{PATTERN:field_name}. Pattern có thể ghi vào field lồng nhau bằng tên có dấu chấm, ví dụ client.ip.

### 3.2. Built-in patterns

Elasticsearch cung cấp nhiều Grok pattern thông dụng. Một số pattern thường gặp:

| Pattern | Dữ liệu nhận diện |
|---|---|
| IP | IPv4 hoặc IPv6 |
| IPV4 | IPv4 |
| IPV6 | IPv6 |
| WORD | Một từ |
| DATA | Một chuỗi ngắn, không tham lam |
| GREEDYDATA | Phần chuỗi còn lại, tham lam |
| NOTSPACE | Chuỗi không có khoảng trắng |
| NUMBER | Số |
| INT | Số nguyên |
| LOGLEVEL | Mức log phổ biến |
| TIMESTAMP_ISO8601 | Timestamp theo ISO 8601 |
| HTTPDATE | Ngày trong HTTP log |
| URIPATH | URI path |
| URIPARAM | URI query parameter |

Danh sách pattern phụ thuộc bộ Grok patterns của phiên bản. Kiểm tra pattern cụ thể thay vì giả định mọi pattern đều có mặt trên mọi bản cài.

### 3.3. Named capture

Named capture đặt kết quả match vào field:

```text
%{IP:client.ip}
%{WORD:http.request.method}
%{NUMBER:http.response.status_code}
```

Với tên field dạng dotted path, Elasticsearch tạo cấu trúc object tương ứng khi index nếu không có xung đột mapping.

Tên field nên thống nhất với schema của hệ thống. Nếu đã dùng ECS, cân nhắc tên như client.ip, http.request.method, http.response.status_code và event.original.

### 3.4. Grok pattern cho Apache access log

Tạo pipeline:

```http
PUT /_ingest/pipeline/apache-grok-003
{
  "description": "Parse a simple Apache combined-style access log",
  "processors": [
    {
      "grok": {
        "field": "message",
        "patterns": [
          "^%{IP:client.ip} - - \\[%{HTTPDATE:apache.timestamp}\\] \"%{WORD:http.request.method} %{NOTSPACE:url.path} HTTP/%{NUMBER:http.version}\" %{NUMBER:http.response.status_code:int} %{NUMBER:http.response.body.bytes:long}$"
        ]
      }
    },
    {
      "date": {
        "field": "apache.timestamp",
        "target_field": "@timestamp",
        "formats": ["dd/MMM/yyyy:HH:mm:ss Z"],
        "locale": "ENGLISH"
      }
    }
  ]
}
```

Pattern tách:
- IP client.
- Timestamp trong dấu ngoặc vuông.
- HTTP method.
- URL path.
- HTTP version.
- Status code dạng integer.
- Response bytes dạng long.

Date processor parse chuỗi timestamp thành kiểu date trong @timestamp. Timestamp mẫu có offset +0700, nên kết quả được chuẩn hóa về thời điểm tương ứng theo UTC khi hiển thị trong response.

### 3.5. Kiểm thử bằng simulate

```http
POST /_ingest/pipeline/apache-grok-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "203.0.113.10 - - [29/Nov/2026:09:30:00 +0700] \"GET /products/42 HTTP/1.1\" 200 1536"
      }
    }
  ]
}
```

Kết quả cần có các field:
- client.ip: 203.0.113.10.
- http.request.method: GET.
- url.path: /products/42.
- http.version: 1.1.
- http.response.status_code: 200 dạng số.
- http.response.body.bytes: 1536 dạng số.
- @timestamp: thời điểm parse từ timestamp gốc.

_simulate chạy thử pipeline trên document mẫu và trả kết quả xử lý; nó không ghi document vào index.

### 3.6. Nhiều pattern cho nhiều biến thể

Một log source có thể phát ra nhiều format. patterns cho phép thử lần lượt:

```json
{
  "grok": {
    "field": "message",
    "patterns": [
      "%{IP:client.ip} %{WORD:method} %{URIPATH:path}",
      "%{IP:client.ip} - - %{GREEDYDATA:remainder}"
    ]
  }
}
```

Pattern nên được sắp xếp từ cụ thể tới tổng quát. Nếu pattern tổng quát đứng trước, nó có thể match sớm và tạo field ít hữu ích hơn.

Không dùng một pattern GREEDYDATA quá rộng làm phương án đầu tiên nếu mục tiêu là parse chi tiết.

### 3.7. Custom pattern definitions

Khi format nội bộ có token riêng, định nghĩa pattern dùng lại:

```http
PUT /_ingest/pipeline/app-grok-003
{
  "processors": [
    {
      "grok": {
        "field": "message",
        "pattern_definitions": {
          "APP_LEVEL": "TRACE|DEBUG|INFO|WARN|ERROR",
          "APP_SERVICE": "[a-z][a-z0-9_-]*"
        },
        "patterns": [
          "^%{TIMESTAMP_ISO8601:timestamp} %{APP_LEVEL:log.level} %{APP_SERVICE:service.name} %{GREEDYDATA:message_detail}$"
        ]
      }
    }
  ]
}
```

APP_LEVEL và APP_SERVICE là pattern do ứng dụng đặt tên. Khi dùng custom pattern, giữ regex đơn giản, có tên rõ nghĩa và có test cho dữ liệu hợp lệ lẫn không hợp lệ.

### 3.8. Chuyển kiểu ngay trong Grok

Grok hỗ trợ type conversion trong named capture:

```text
%{NUMBER:http.response.status_code:int}
%{NUMBER:http.response.body.bytes:long}
```

Điều này giúp field được tạo với kiểu số ngay từ kết quả Grok. Chỉ dùng kiểu chuyển đổi khi pattern chắc chắn nhận dữ liệu hợp lệ; nếu không, processor có thể thất bại.

Các kiểu chuyển đổi được hỗ trợ cần được xác minh theo phiên bản Elasticsearch. Với logic chuyển đổi phức tạp, có thể parse thành string trước rồi dùng convert processor riêng để dễ kiểm soát lỗi.

### 3.9. Pattern anchoring và dữ liệu thừa

Dùng ^ và $ khi muốn pattern match toàn bộ chuỗi. Nếu không anchor, regex có thể match một phần trong chuỗi và để lại phần đầu/cuối chưa được kiểm tra, tùy cấu trúc pattern.

Nếu nguồn log có prefix/suffix mới, cập nhật pattern hoặc thêm biến thể có chủ đích. Đừng vội dùng GREEDYDATA để nuốt mọi phần dư vì có thể che giấu thay đổi format.

### 3.10. Hiệu năng và regex

Grok sử dụng regex; pattern phức tạp có thể tốn CPU. Một số lưu ý:
- Ưu tiên pattern cụ thể, giới hạn phạm vi match.
- Tránh nhiều nhánh lồng nhau không cần thiết.
- Hạn chế GREEDYDATA xuất hiện nhiều lần trong cùng pattern.
- Đặt pattern phổ biến trước pattern hiếm khi dùng nhiều pattern.
- Kiểm thử với chuỗi dài và input lỗi.
- Đo ingest throughput trước khi triển khai diện rộng.

Nếu format có delimiter cố định, Dissect thường là lựa chọn gọn hơn.

## 4. Dissect processor

### 4.1. Cách hoạt động

Dissect tách chuỗi dựa trên delimiter được viết trực tiếp trong pattern. Các phần capture được đánh dấu bằng %{field}.

Ví dụ input:

```text
2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully
```

Pattern:

```text
%{event_time} %{log_level} %{service_name} %{status} %{duration_ms} %{detail}
```

Các khoảng trắng trong pattern là delimiter. Phần cuối detail nhận nội dung còn lại sau delimiter trước nó.

### 4.2. Cấu hình Dissect processor

```http
PUT /_ingest/pipeline/app-dissect-003
{
  "description": "Parse a delimiter-stable application log",
  "processors": [
    {
      "dissect": {
        "field": "message",
        "pattern": "%{event_time} %{log_level} %{service_name} %{status} %{duration_ms} %{detail}",
        "trim_values": "both"
      }
    },
    {
      "lowercase": {
        "field": "log_level"
      }
    },
    {
      "convert": {
        "field": "status",
        "type": "integer"
      }
    },
    {
      "convert": {
        "field": "duration_ms",
        "type": "long"
      }
    },
    {
      "date": {
        "field": "event_time",
        "target_field": "@timestamp",
        "formats": ["ISO8601"]
      }
    }
  ]
}
```

trim_values: both loại khoảng trắng ở đầu/cuối giá trị được capture. Dissect không tự chuyển status thành integer hoặc duration_ms thành long; hai processor convert đảm nhiệm việc đó.

### 4.3. Simulate Dissect

```http
POST /_ingest/pipeline/app-dissect-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully"
      }
    }
  ]
}
```

Kết quả mong đợi:
- event_time: chuỗi timestamp gốc.
- log_level: info.
- service_name: catalog-api.
- status: integer 200.
- duration_ms: long 34.
- detail: request completed successfully.
- @timestamp: date được parse từ ISO 8601.

### 4.4. Delimiter phải ổn định

Dissect phù hợp khi delimiter và thứ tự field được kiểm soát. Nếu message có thể chứa delimiter, cần escape delimiter ở nguồn hoặc chọn format có cấu trúc tốt hơn.

Ví dụ nếu delimiter là dấu gạch đứng:

```text
2026-11-29T09:30:00Z|INFO|catalog-api|request completed
```

Pattern:

```text
%{event_time}|%{log_level}|%{service_name}|%{detail}
```

Dấu gạch đứng trong Dissect pattern là delimiter literal, không phải toán tử OR regex.

### 4.5. Capture nhiều phần vào cùng field

Dissect có key modifier để xử lý một số cấu trúc nâng cao. Modifier + dùng để append các phần capture tiếp theo vào cùng một field:

```text
%{first} %{+full_name} %{+full_name}
```

Với input:

```text
event Nguyen Van
```

Các phần capture có thể được ghép vào full_name. Có thể cấu hình append_separator để chỉ định chuỗi nối giữa các phần append; nếu không, giá trị mặc định là chuỗi rỗng.

Modifier ? dùng để bỏ qua phần capture. Các modifier nâng cao cần được thử trên ví dụ thực tế và phiên bản cluster vì pattern trở nên khó đọc hơn nếu lạm dụng.

### 4.6. Khi Dissect thất bại

Các nguyên nhân phổ biến:
- Thiếu delimiter.
- Field có delimiter bất ngờ.
- Thứ tự trường thay đổi.
- Input bị truncate.
- Pattern không phản ánh format thực.

Dissect là parser theo cấu trúc. Nếu format thay đổi tùy ý, hãy dùng Grok hoặc chuẩn hóa format ở nguồn.

## 5. Split processor

### 5.1. Từ chuỗi sang mảng

Split chia một field string thành array dựa trên separator regex.

Ví dụ:

```http
PUT /_ingest/pipeline/split-tags-003
{
  "processors": [
    {
      "split": {
        "field": "tags_csv",
        "separator": ",",
        "target_field": "tags"
      }
    }
  ]
}
```

Input:

```json
{
  "tags_csv": "Elasticsearch, Search, Database"
}
```

Output:

```json
{
  "tags_csv": "Elasticsearch, Search, Database",
  "tags": [
    "Elasticsearch",
    " Search",
    " Database"
  ]
}
```

Split giữ phần tử như được tách. Nếu có khoảng trắng quanh mỗi phần tử, hãy chuẩn hóa chúng sau đó.

### 5.2. Separator là regular expression

separator là regex, không phải lúc nào cũng là một ký tự literal. Dấu phẩy đơn giản có thể dùng trực tiếp. Nếu delimiter là ký tự đặc biệt trong regex, cần escape đúng lớp JSON và regex.

Ví dụ split theo dấu phẩy hoặc dấu chấm phẩy:

```json
{
  "split": {
    "field": "labels",
    "separator": "[,;]",
    "target_field": "label_items"
  }
}
```

Với separator phức tạp, hãy kiểm tra escaping trong JSON string và thử bằng _simulate.

### 5.3. Trim từng phần tử bằng foreach

trim xử lý chuỗi. Khi field là array, dùng foreach để áp dụng processor cho từng phần tử:

```http
PUT /_ingest/pipeline/split-tags-trim-003
{
  "processors": [
    {
      "split": {
        "field": "tags_csv",
        "separator": ",",
        "target_field": "tags"
      }
    },
    {
      "foreach": {
        "field": "tags",
        "processor": {
          "trim": {
            "field": "_ingest._value"
          }
        }
      }
    }
  ]
}
```

_ingest._value đại diện giá trị phần tử hiện tại trong foreach. Sau bước này, các tag không còn khoảng trắng thừa ở đầu/cuối.

### 5.4. Split theo nhiều loại separator

Ví dụ dữ liệu có thể dùng dấu phẩy, dấu chấm phẩy hoặc dấu gạch đứng:

```json
{
  "split": {
    "field": "categories_raw",
    "separator": "\\s*(?:,|;|\\|)\\s*",
    "target_field": "categories"
  }
}
```

Regex này cho phép khoảng trắng tùy chọn quanh delimiter. Dấu gạch đứng nằm ngoài character class nên được escape thành \\| trong JSON string để trở thành delimiter literal trong regex.

Chỉ dùng regex tổng quát khi format nguồn thực sự cho phép nhiều delimiter. Nếu delimiter có ý nghĩa trong giá trị, việc split có thể làm hỏng dữ liệu.

### 5.5. Trường hợp field rỗng hoặc thiếu

Cần xác định rõ hành vi nghiệp vụ khi field không có:
- Field không tồn tại.
- Field là null.
- Chuỗi rỗng.
- Chuỗi chỉ có delimiter.
- Có phần tử rỗng ở đầu/cuối.

ignore_missing: true hữu ích khi field có thể không tồn tại hoặc null. Nó không có nghĩa là mọi lỗi parse đều được bỏ qua. Với giá trị rỗng, hãy quyết định có giữ array rỗng, loại field hay ghi nhận lỗi bằng pipeline logic phù hợp.

## 6. Chuẩn hóa chuỗi sau khi parse

### 6.1. Lowercase và uppercase

lowercase chuyển chuỗi thành chữ thường; uppercase chuyển thành chữ hoa.

```http
PUT /_ingest/pipeline/normalize-level-003
{
  "processors": [
    {
      "lowercase": {
        "field": "log_level",
        "ignore_missing": true
      }
    },
    {
      "uppercase": {
        "field": "environment",
        "ignore_missing": true
      }
    }
  ]
}
```

Chuẩn hóa casing giúp giá trị keyword nhất quán, ví dụ INFO, Info và info không bị phân tán thành nhiều term khác nhau.

### 6.2. Trim khoảng trắng

trim loại bỏ khoảng trắng ở hai đầu chuỗi:

```json
{
  "trim": {
    "field": "service_name",
    "ignore_missing": true
  }
}
```

Trim không xóa khoảng trắng giữa các từ. Nếu cần gộp nhiều khoảng trắng liên tiếp, dùng gsub.

### 6.3. Gsub và regex replacement

gsub thay thế các phần khớp regex trong chuỗi:

```json
{
  "gsub": {
    "field": "message",
    "pattern": "\\s+",
    "replacement": " "
  }
}
```

Ví dụ trên gộp chuỗi whitespace liên tiếp thành một dấu cách. Cần thận trọng khi chạy trước Dissect: nếu delimiter format phụ thuộc chính xác số dấu cách hoặc tab, chuẩn hóa có thể làm thay đổi cấu trúc cần parse.

### 6.4. Thứ tự normalize và parse

Có hai hướng:
- Normalize trước khi parse nếu biến thể chỉ là khoảng trắng/casing không ảnh hưởng cấu trúc.
- Parse trước rồi normalize field riêng nếu mỗi field có quy tắc khác nhau.

Không lowercase toàn bộ message trước Grok nếu dữ liệu có case-sensitive token hoặc cần giữ nguyên nội dung gốc. Có thể giữ message nguyên bản và chỉ chuẩn hóa field đã capture.

### 6.5. Split và foreach với lowercase

Nếu cần chuẩn hóa cả array:

```json
{
  "foreach": {
    "field": "tags",
    "processor": {
      "lowercase": {
        "field": "_ingest._value"
      }
    }
  }
}
```

Có thể kết hợp trim rồi lowercase trong một nested pipeline/foreach sequence tùy cấu hình. Hãy kiểm tra thứ tự để khoảng trắng được loại trước khi chuẩn hóa casing.

## 7. Chuyển kiểu và parse ngày

### 7.1. Vì sao cần kiểu dữ liệu đúng?

Nếu status được lưu thành text/keyword, aggregation số và range query sẽ không hoạt động như field integer. Nếu timestamp chỉ là string, date histogram không thể dùng nó như field date.

Sau khi parse chuỗi, hãy chuyển field sang kiểu phù hợp trước khi index.

### 7.2. Convert processor

Ví dụ:

```json
{
  "convert": {
    "field": "status",
    "type": "integer"
  }
}
```

Một số kiểu thường dùng:
- integer
- long
- float
- double
- boolean
- string

Chỉ chuyển kiểu khi dữ liệu đầu vào hợp lệ. Chuỗi unknown không thể chuyển thành integer; nếu không xử lý lỗi, pipeline có thể thất bại.

### 7.3. Date processor

Date processor parse chuỗi ngày theo một hoặc nhiều format:

```json
{
  "date": {
    "field": "event_time",
    "target_field": "@timestamp",
    "formats": ["ISO8601"]
  }
}
```

Có thể dùng format tùy chỉnh nếu nguồn không theo ISO 8601:

```json
{
  "date": {
    "field": "apache.timestamp",
    "target_field": "@timestamp",
    "formats": ["dd/MMM/yyyy:HH:mm:ss Z"],
    "locale": "ENGLISH"
  }
}
```

Nếu timestamp có timezone offset, parser sử dụng offset đó để xác định thời điểm. Nếu nguồn không chứa timezone, cần cấu hình timezone theo hợp đồng dữ liệu thay vì dựa vào timezone mặc định của máy.

### 7.4. Giữ raw field

Trong giai đoạn triển khai, nên giữ lại chuỗi nguồn như message hoặc event.original để:
- Điều tra lỗi parse.
- So sánh field đã tách với input.
- Điều chỉnh pattern khi log format thay đổi.
- Phục vụ audit.

Chỉ remove raw field khi có lý do rõ ràng về dung lượng và vẫn còn nguồn dữ liệu có thể truy xuất.

## 8. Quản lý lỗi: ignore_missing, ignore_failure và on_failure

### 8.1. ignore_missing

ignore_missing: true cho phép processor bỏ qua khi field được chỉ định không tồn tại hoặc null, tùy processor.

Nó phù hợp với field tùy chọn. Nó không bỏ qua lỗi khi field tồn tại nhưng sai định dạng.

### 8.2. ignore_failure

ignore_failure: true yêu cầu pipeline bỏ qua lỗi của processor đó và tiếp tục. Dùng khi lỗi ở bước đó không làm document mất giá trị nghiệp vụ.

Không bật hàng loạt cho mọi processor vì lỗi parse có thể bị che giấu và dữ liệu sai vẫn được index.

### 8.3. on_failure ở processor

Có thể gắn handler trực tiếp vào processor:

```http
PUT /_ingest/pipeline/dissect-with-failure-003
{
  "processors": [
    {
      "dissect": {
        "field": "message",
        "pattern": "%{event_time} %{log_level} %{service_name} %{status} %{duration_ms} %{detail}",
        "on_failure": [
          {
            "set": {
              "field": "ingest.error",
              "value": "dissect_parse_failed"
            }
          }
        ]
      }
    }
  ]
}
```

Nếu Dissect thất bại, on_failure đặt field lỗi để quan sát. Document có thể tiếp tục qua pipeline sau khi handler hoàn tất.

### 8.4. on_failure ở cấp pipeline

Pipeline có thể khai báo on_failure chung để xử lý lỗi không được processor xử lý riêng:

```json
{
  "processors": [
    {
      "convert": {
        "field": "status",
        "type": "integer"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest.error",
        "value": "pipeline_processing_failed"
      }
    }
  ]
}
```

Nếu không có handler phù hợp và processor thất bại, thao tác index có thể bị lỗi. Cần quyết định rõ document lỗi nên bị từ chối, đưa vào dead-letter index hoặc được index cùng trạng thái parse error.

### 8.5. Phân biệt các cách xử lý

| Cấu hình | Khi nào áp dụng | Hệ quả |
|---|---|---|
| ignore_missing | Field không tồn tại/null | Bỏ qua processor cho field thiếu |
| ignore_failure | Processor phát sinh lỗi | Bỏ qua lỗi và tiếp tục |
| on_failure | Processor/pipeline thất bại | Chạy các processor xử lý lỗi |
| Không cấu hình handler | Processor thất bại | Pipeline/index request có thể thất bại |

Nên ghi lại lỗi có cấu trúc, ví dụ ingest.error, event.kind hoặc tags, để có thể lọc và theo dõi tỷ lệ parse failure.

### 8.6. Không biến lỗi thành dữ liệu thành công

Nếu Grok không parse được log, không nên tự gán status mặc định 200 hoặc timestamp hiện tại rồi coi document hợp lệ. Giữ raw message, đánh dấu lỗi và đưa vào quy trình sửa dữ liệu.

## 9. Kết hợp Grok, Dissect, Split và processor chuẩn hóa

### 9.1. Pipeline có nhiều bước

Một pipeline có thể:
1. Dùng Dissect tách format log ổn định.
2. Dùng lowercase để chuẩn hóa log level.
3. Dùng convert cho status và duration.
4. Dùng date để parse timestamp.
5. Dùng Split cho tag CSV.
6. Dùng foreach + trim cho từng tag.

Ví dụ pipeline hoàn chỉnh:

```http
PUT /_ingest/pipeline/app-events-003
{
  "description": "Parse application event fields and normalize tags",
  "processors": [
    {
      "dissect": {
        "field": "message",
        "pattern": "%{event_time} %{log_level} %{service_name} %{status} %{duration_ms} %{detail}",
        "trim_values": "both",
        "ignore_missing": true,
        "on_failure": [
          {
            "set": {
              "field": "ingest.error",
              "value": "dissect_parse_failed"
            }
          }
        ]
      }
    },
    {
      "lowercase": {
        "field": "log_level",
        "ignore_missing": true
      }
    },
    {
      "convert": {
        "field": "status",
        "type": "integer",
        "ignore_missing": true
      }
    },
    {
      "convert": {
        "field": "duration_ms",
        "type": "long",
        "ignore_missing": true
      }
    },
    {
      "date": {
        "field": "event_time",
        "target_field": "@timestamp",
        "formats": ["ISO8601"],
        "ignore_missing": true,
        "on_failure": [
          {
            "set": {
              "field": "ingest.error",
              "value": "date_parse_failed"
            }
          }
        ]
      }
    },
    {
      "split": {
        "field": "tags_csv",
        "separator": ",",
        "target_field": "tags",
        "ignore_missing": true
      }
    },
    {
      "foreach": {
        "field": "tags",
        "ignore_missing": true,
        "processor": {
          "trim": {
            "field": "_ingest._value"
          }
        }
      }
    }
  ]
}
```

Pipeline giữ message gốc để debug. Các field parse được thêm vào document; lỗi ở Dissect hoặc Date được ghi vào ingest.error.

### 9.2. Simulate pipeline hoàn chỉnh

```http
POST /_ingest/pipeline/app-events-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully",
        "tags_csv": " Elasticsearch, Search , Database "
      }
    },
    {
      "_source": {
        "message": "2026-11-29T09:31:00+07:00 WARN search-api 503 120 upstream timeout",
        "tags_csv": "Search, Reliability"
      }
    }
  ]
}
```

Kết quả cần xác nhận:
- log_level thành info và warn.
- status là số nguyên.
- duration_ms là số nguyên dài.
- @timestamp là date.
- tags là array không còn khoảng trắng ở đầu/cuối.
- message vẫn giữ nguyên nội dung đầu vào.

### 9.3. Conditional processor

Có thể dùng if để chỉ chạy processor khi điều kiện đúng. Ví dụ chỉ parse khi message tồn tại:

```json
{
  "lowercase": {
    "field": "log_level",
    "if": "ctx.log_level != null"
  }
}
```

Điều kiện được đánh giá bằng Painless trong ingest context. Giữ biểu thức ngắn và kiểm tra null rõ ràng; không dùng script phức tạp để thay thế parser chuyên dụng.

### 9.4. Pipeline processor

Một pipeline có thể gọi pipeline khác bằng processor pipeline. Điều này cho phép tách parser theo nguồn log và tái sử dụng bước chuẩn hóa chung.

Ví dụ khái niệm:
- apache-grok-003: chỉ parse Apache.
- app-dissect-003: chỉ parse application log.
- normalize-common-003: chuẩn hóa field chung.

Khi gọi pipeline con, quản lý version và failure behavior cẩn thận để tránh vòng gọi lặp hoặc xử lý cùng field nhiều lần.

## 10. Thực hành: xây pipeline xử lý ba dạng chuỗi

Bài lab dùng Kibana Dev Tools Console. Tạo pipeline riêng cho Grok, Dissect và Split; sau đó index một event qua pipeline kết hợp. Tên tài nguyên có hậu tố 003 để tránh va chạm với dữ liệu khác.

### 10.1. Preflight

Kiểm tra các tài nguyên trước khi tạo:

```http
GET /_ingest/pipeline/apache-grok-003
GET /_ingest/pipeline/app-dissect-003
GET /_ingest/pipeline/app-events-003
HEAD /es-lab-ingest-003
```

Nếu tài nguyên đã tồn tại, chọn tên khác và thay thống nhất trong request. Không xóa pipeline/index đang được hệ thống khác sử dụng.

### 10.2. T01 — Grok parse Apache log

Tạo pipeline Grok như mục 3.4 rồi chạy simulate:

```http
POST /_ingest/pipeline/apache-grok-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "203.0.113.10 - - [29/Nov/2026:09:30:00 +0700] \"GET /products/42 HTTP/1.1\" 200 1536"
      }
    },
    {
      "_source": {
        "message": "198.51.100.8 - - [29/Nov/2026:09:31:10 +0700] \"POST /api/orders HTTP/1.1\" 201 512"
      }
    }
  ]
}
```

Expected:
- Hai document được parse.
- client.ip lần lượt là 203.0.113.10 và 198.51.100.8.
- http.request.method lần lượt là GET và POST.
- Status code là số 200 và 201.
- Response bytes là số 1536 và 512.
- Timestamp có offset +0700 được chuẩn hóa về UTC.

### 10.3. T02 — Dissect application log

Tạo pipeline app-dissect-003 như mục 4.2 rồi simulate:

```http
POST /_ingest/pipeline/app-dissect-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully"
      }
    },
    {
      "_source": {
        "message": "2026-11-29T09:31:00+07:00 WARN search-api 503 120 upstream timeout"
      }
    }
  ]
}
```

Expected:
- service_name: catalog-api, search-api.
- log_level: info, warn.
- status: 200, 503 dạng integer.
- duration_ms: 34, 120 dạng long.
- detail: phần thông điệp còn lại sau các delimiter.

### 10.4. T03 — Split tag CSV

Tạo pipeline:

```http
PUT /_ingest/pipeline/split-tags-003
{
  "processors": [
    {
      "split": {
        "field": "tags_csv",
        "separator": ",",
        "target_field": "tags",
        "ignore_missing": true
      }
    },
    {
      "foreach": {
        "field": "tags",
        "ignore_missing": true,
        "processor": {
          "trim": {
            "field": "_ingest._value"
          }
        }
      }
    }
  ]
}
```

Simulate:

```http
POST /_ingest/pipeline/split-tags-003/_simulate
{
  "docs": [
    {
      "_source": {
        "tags_csv": " Elasticsearch, Search , Database "
      }
    }
  ]
}
```

Expected array:
- Elasticsearch
- Search
- Database

### 10.5. T04 — Pipeline tổng hợp

Tạo pipeline app-events-003 như mục 9.1 và chạy:

```http
POST /_ingest/pipeline/app-events-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully",
        "tags_csv": " Elasticsearch, Search , Database "
      }
    },
    {
      "_source": {
        "message": "2026-11-29T09:31:00+07:00 WARN search-api 503 120 upstream timeout",
        "tags_csv": "Search, Reliability"
      }
    }
  ]
}
```

Kiểm tra từng field sau mỗi processor. Nếu detail nhận sai phần còn lại, xem lại delimiter trong Dissect pattern. Nếu tag còn khoảng trắng, kiểm tra foreach và _ingest._value.

### 10.6. T05 — Parse failure

Gửi input không đúng format:

```http
POST /_ingest/pipeline/app-events-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "malformed application event",
        "tags_csv": "Search, Database"
      }
    }
  ]
}
```

Expected:
- Dissect không tạo đủ field.
- ingest.error được đặt thành dissect_parse_failed.
- Các processor sau có ignore_missing tiếp tục an toàn.
- message gốc vẫn được giữ lại.

Đây là ví dụ về việc đánh dấu lỗi parse mà vẫn giữ document để điều tra. Với dữ liệu không được phép index nếu parse thất bại, hãy để pipeline thất bại hoặc route document sang dead-letter index theo chính sách vận hành.

### 10.7. T06 — Tạo index với default pipeline

Sau khi kiểm thử pipeline, tạo index:

```http
PUT /es-lab-ingest-003
{
  "settings": {
    "index.default_pipeline": "app-events-003"
  },
  "mappings": {
    "properties": {
      "message": { "type": "text" },
      "event_time": { "type": "keyword" },
      "log_level": { "type": "keyword" },
      "service_name": { "type": "keyword" },
      "status": { "type": "integer" },
      "duration_ms": { "type": "long" },
      "detail": { "type": "text" },
      "tags_csv": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "@timestamp": { "type": "date" },
      "ingest": {
        "properties": {
          "error": { "type": "keyword" }
        }
      }
    }
  }
}
```

Index sẽ chạy app-events-003 khi request không chỉ định pipeline khác.

### 10.8. T07 — Index document qua default pipeline

```http
POST /es-lab-ingest-003/_doc
{
  "message": "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully",
  "tags_csv": "Elasticsearch, Search, Database"
}
```

Kiểm tra document:

```http
GET /es-lab-ingest-003/_search
{
  "query": {
    "term": {
      "service_name": "catalog-api"
    }
  }
}
```

Expected:
- Document có log_level=info.
- status=200 là integer.
- duration_ms=34 là long.
- @timestamp là date.
- tags là array keyword.
- message và tags_csv gốc vẫn tồn tại.

### 10.9. T08 — Đếm theo status và service

Sau khi index thêm một vài event, aggregation có thể dùng field đã parse:

```http
GET /es-lab-ingest-003/_search
{
  "size": 0,
  "aggs": {
    "by_status": {
      "terms": {
        "field": "status"
      }
    },
    "by_service": {
      "terms": {
        "field": "service_name"
      }
    }
  }
}
```

Nếu field status bị mapping thành text/keyword, kết quả vẫn có thể group theo term nhưng range query và phép tính số sẽ không có semantics mong muốn. Vì vậy, kiểm tra mapping và giá trị sau pipeline.

### 10.10. T09 — Xử lý nhiều delimiter trong Split

```http
PUT /_ingest/pipeline/split-labels-003
{
  "processors": [
    {
      "split": {
        "field": "labels_raw",
        "separator": "\\s*(?:,|;|\\|)\\s*",
        "target_field": "labels"
      }
    },
    {
      "foreach": {
        "field": "labels",
        "processor": {
          "trim": {
            "field": "_ingest._value"
          }
        }
      }
    }
  ]
}
POST /_ingest/pipeline/split-labels-003/_simulate
{
  "docs": [
    {
      "_source": {
        "labels_raw": "search, database; observability | security"
      }
    }
  ]
}
```

Expected labels gồm search, database, observability, security. Nếu delimiter literal có ý nghĩa trong dữ liệu, không dùng pattern này vì regex sẽ tách tại mọi delimiter khớp.

### 10.11. T10 — Kiểm tra field thiếu

```http
POST /_ingest/pipeline/split-tags-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "event without tags"
      }
    }
  ]
}
```

Với ignore_missing: true, Split được bỏ qua khi tags_csv không tồn tại. Document không nên bị từ chối chỉ vì field tag tùy chọn bị thiếu.

### 10.12. Bảng kiểm tra lab

| Test | Mục tiêu | Kết quả cần xác nhận |
|---|---|---|
| T01 | Grok Apache | IP, method, path, status, bytes và timestamp |
| T02 | Dissect application log | Field tách đúng, status/duration đúng kiểu |
| T03 | Split tag CSV | Array đã trim |
| T04 | Pipeline tổng hợp | Processor chạy đúng thứ tự |
| T05 | Parse failure | Có ingest.error, giữ message gốc |
| T06 | Default pipeline | Index settings tham chiếu pipeline đúng |
| T07 | Index qua pipeline | Document đã parse xuất hiện trong index |
| T08 | Aggregation | Group theo status và service |
| T09 | Multi delimiter | Split theo comma/semicolon/pipe |
| T10 | Missing field | Bỏ qua field tùy chọn đúng cấu hình |

Các request lab cần được chạy theo thứ tự: tạo pipeline, simulate, tạo index, index document rồi kiểm tra search/aggregation. _simulate không tạo index và không thay thế bước xác minh mapping.

## 11. Vận hành và quản lý pipeline

### 11.1. Đặt pipeline trong index settings

index.default_pipeline hữu ích khi mọi document của index cần cùng quy tắc ingest. Nếu một request chỉ định pipeline khác, request pipeline có thể thay default pipeline theo semantics của Elasticsearch.

index.final_pipeline dùng cho bước xử lý cuối cùng áp dụng theo cấu hình index. Hãy kiểm tra thứ tự và hành vi khi kết hợp default, request và final pipeline trên phiên bản đang dùng.

### 11.2. Kiểm tra pipeline đã lưu

Lấy pipeline:

```http
GET /_ingest/pipeline/app-events-003
```

Liệt kê pipeline:

```http
GET /_ingest/pipeline
```

Kiểm tra pipeline trước khi cập nhật để tránh thay đổi nhầm tài nguyên đang được nhiều index sử dụng.

### 11.3. Cập nhật pipeline

Khi thay đổi pattern hoặc thứ tự processor, cập nhật pipeline bằng PUT /_ingest/pipeline/<id>. Pipeline mới sẽ được dùng cho các request ingest sau khi cập nhật được cluster chấp nhận.

Nên version hóa pipeline name khi thay đổi lớn, ví dụ app-events-v1, app-events-v2, để có thể kiểm thử và rollback dễ hơn.

### 11.4. Reindex dữ liệu cũ

Pipeline không tự xử lý lại document đã tồn tại. Nếu muốn parse lại dữ liệu cũ:
- Dùng Reindex API với dest.pipeline.
- Ghi sang index mới rồi kiểm tra kết quả.
- Dùng alias cutover nếu cần đổi index phục vụ đọc.
- Giữ index cũ trong thời gian rollback.

Không reindex đè lên index production khi chưa đánh giá xung đột ID, mapping và khả năng rollback.

### 11.5. Pipeline versioning

Quản lý:
- Pipeline ID/version.
- Parser format version.
- Source system version.
- Thời điểm cập nhật.
- Bộ mẫu log kiểm thử.
- Tỷ lệ parse success/failure.

Một thay đổi nhỏ trong regex có thể làm thay đổi cách parse hàng triệu document. Nên có regression samples để phát hiện trước khi rollout.

### 11.6. Throughput và backpressure

Processor phức tạp làm tăng thời gian ingest. Theo dõi:
- Indexing throughput.
- Ingest processor time và count.
- Bulk request latency.
- Tỷ lệ lỗi pipeline.
- Queue/rejection và thread pool liên quan.
- CPU của ingest nodes.

Nếu Grok là bottleneck, xem lại pattern và cân nhắc Dissect khi format ổn định. Nếu pipeline gọi enrichment processor bên ngoài hoặc lookup lớn, cân nhắc tách xử lý trước Elasticsearch.

### 11.7. Ingest node

Elasticsearch có thể cấu hình node chuyên xử lý ingest. Khi workload parse lớn, phân bổ ingest role và tài nguyên phù hợp. Tuy nhiên, không nên thêm node chỉ dựa trên số lượng processor; hãy đo CPU, latency và throughput thực tế.

## 12. Thiết kế parser dễ bảo trì

### 12.1. Giữ raw input

Giữ field gốc giúp tái xử lý khi parser thay đổi. Với log, message hoặc event.original là nơi lưu nội dung ban đầu.

Nếu cần xóa raw field vì dung lượng, hãy chắc chắn dữ liệu gốc đã được lưu ở nơi khác và có thể truy xuất.

### 12.2. Tách parser theo nguồn

Không nên dùng một Grok pattern khổng lồ cho mọi nguồn. Tách pipeline theo log type:
- Apache access.
- Nginx access.
- Application log.
- Audit event.
- Network/security event.

Có thể dùng pipeline processor để gọi parser chuyên biệt rồi gọi pipeline normalize chung.

### 12.3. Schema field nhất quán

Hai hệ thống có thể đặt tên khác nhau cho cùng một khái niệm. Chuẩn hóa về schema dùng chung:
- client.ip
- service.name
- log.level
- http.request.method
- http.response.status_code
- event.duration
- @timestamp

Nếu dùng ECS, kiểm tra tên và kiểu field theo phiên bản ECS phù hợp. Không tự đặt field có cùng tên nhưng kiểu khác giữa các index.

### 12.4. Không để mapping động tạo kiểu sai

Nếu field lần đầu xuất hiện dưới dạng string, dynamic mapping có thể tạo mapping text/keyword. Các document sau không thể tự đổi field đó thành integer chỉ vì pipeline convert.

Tạo mapping tường minh cho field quan trọng trước khi ingest. Kiểm tra mapping bằng:

```http
GET /es-lab-ingest-003/_mapping
```

### 12.5. Tách lỗi parse khỏi lỗi index

Parse failure và mapping/index failure là hai loại lỗi khác nhau:
- Parse failure: parser không nhận dạng được chuỗi.
- Conversion failure: chuỗi không chuyển được sang kiểu yêu cầu.
- Mapping failure: giá trị không tương thích mapping hiện tại.
- Indexing failure: shard, quota hoặc hạ tầng từ chối ghi.

Gắn lỗi parse vào field riêng giúp phân tích dữ liệu. Lỗi mapping/index vẫn cần xử lý ở response của bulk/index API.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Grok không match | Pattern không phản ánh format thực | Kiểm tra raw message và pattern theo từng phần |
| Grok match sai field | Pattern quá tổng quát hoặc thiếu anchor | Dùng pattern cụ thể, thêm ^ và $ |
| Grok tốn CPU | Regex phức tạp/backtracking | Đơn giản hóa pattern, giới hạn input |
| Dissect thiếu field | Delimiter hoặc thứ tự không đúng | So sánh input với pattern theo từng delimiter |
| Dissect cắt nhầm message | Nội dung có chứa delimiter | Escape delimiter ở nguồn hoặc đổi format |
| Split không tách như mong muốn | Separator là regex và escaping sai | Kiểm tra regex cùng JSON escaping |
| Array còn khoảng trắng | Chưa trim từng phần tử | Dùng foreach + trim |
| Convert thất bại | Chuỗi không phải số hợp lệ | Validate hoặc gắn on_failure |
| Date parse lỗi | Format/locale/timezone không đúng | Kiểm tra timestamp mẫu và date format |
| Field không xuất hiện | Field nguồn thiếu hoặc ignore_missing | Kiểm tra input và ignore_missing |
| Lỗi bị che giấu | ignore_failure bật quá rộng | Ghi error field hoặc bỏ ignore_failure |
| Pipeline không chạy | Index không gắn pipeline hoặc request override | Kiểm tra request param và index settings |
| Document cũ không thay đổi | Pipeline chỉ chạy khi ingest | Reindex dữ liệu cũ qua pipeline |
| Mapping conflict | Field đã được map kiểu khác | Tạo mapping đúng từ đầu hoặc index mới |
| Bulk HTTP 200 nhưng item lỗi | Một số item bị từ chối | Kiểm tra errors và từng items[] |
| Processor chạy sai thứ tự | Tách/convert/date đặt không đúng | Sắp xếp theo dependency field |

### Checklist trước khi triển khai

```text
[ ] Đã xác định format và biến thể của từng nguồn dữ liệu?
[ ] Chọn Grok, Dissect hay Split đúng với cấu trúc?
[ ] Grok pattern có anchor và không quá tham lam?
[ ] Dissect delimiter có ổn định và không xuất hiện bất ngờ trong value?
[ ] Split separator đã được kiểm tra như regex?
[ ] Array đã trim/normalize nếu cần?
[ ] Field số và ngày được convert đúng kiểu?
[ ] Mapping quan trọng được khai báo tường minh?
[ ] Raw message được giữ để debug hoặc có bản nguồn khác?
[ ] ignore_missing chỉ dùng cho field tùy chọn?
[ ] ignore_failure không che lỗi parse quan trọng?
[ ] on_failure ghi nhận lỗi đủ để điều tra?
[ ] Đã chạy _simulate với input hợp lệ và lỗi?
[ ] Đã kiểm tra bulk item-level errors?
[ ] Pipeline đã được version hóa và có regression samples?
[ ] Đã đo throughput và ingest processor time?
[ ] Có kế hoạch reindex cho dữ liệu cũ nếu parser thay đổi?
```

## 14. Tích hợp Java / Spring Data Elasticsearch

Trong ứng dụng Java, có thể tạo ingest pipeline bằng Elasticsearch Java API Client hoặc quản lý pipeline bằng deployment script. Spring Data Elasticsearch tập trung vào thao tác document/search; ingest pipeline vẫn là tính năng của Elasticsearch cluster.

Một luồng triển khai:
1. Tạo pipeline qua API quản trị khi deploy.
2. Tạo index template/mapping với field type rõ ràng.
3. Gửi document qua index/bulk request có chỉ định pipeline hoặc dùng default pipeline.
4. Kiểm tra item-level bulk errors.
5. Đọc document đã parse để xác minh schema.
6. Version hóa pipeline cùng application release.

### 14.1. Tách quản lý pipeline khỏi business code

Không nên hard-code một regex dài trong nhiều service. Đặt pipeline definition trong cấu hình triển khai hoặc module quản trị schema, có version và sample test.

Ứng dụng chỉ cần gửi raw document và định tuyến đúng pipeline/index. Khi format thay đổi, cập nhật pipeline và test fixture tập trung.

### 14.2. Index request với pipeline

Ví dụ về ý tưởng request:

```http
POST /es-lab-ingest-003/_doc?pipeline=app-events-003
{
  "message": "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully",
  "tags_csv": "Elasticsearch, Search"
}
```

Request parameter pipeline chỉ định pipeline cho thao tác ingest đó. Nếu index đã có default pipeline, cần hiểu rõ precedence của request pipeline và final pipeline theo phiên bản cluster.

### 14.3. Java API Client

Pseudo code minh họa:

```java
Map<String, Object> document = Map.of(
    "message", "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed",
    "tags_csv", "Elasticsearch, Search"
);

IndexRequest<Map<String, Object>> request =
    IndexRequest.of(builder -> builder
        .index("es-lab-ingest-003")
        .pipeline("app-events-003")
        .document(document));

client.index(request);
```

Tên type/import có thể khác theo phiên bản Java API Client. Đây là pseudo code định hướng; hãy dùng dependency đúng với cluster và kiểm tra compile trong dự án.

### 14.4. Kiểm thử tích hợp

Nên có test với:
- Một log hợp lệ cho mỗi format.
- Chuỗi có field rỗng.
- Chuỗi có delimiter trong nội dung.
- Timestamp có timezone offset.
- Số không hợp lệ.
- Field tùy chọn bị thiếu.
- Input quá dài hoặc bị truncate.
- Format version cũ và mới.
- Pipeline failure handler.
- Mapping conflict và bulk item error.

Test pipeline bằng _simulate giúp kiểm tra parser độc lập với việc ghi vào index. Integration test vẫn cần xác minh mapping, default pipeline và index response.

## 15. Câu hỏi tự kiểm tra

1. Ingest pipeline chạy ở thời điểm nào trong vòng đời document?
2. Grok khác Dissect ở cách nhận diện ranh giới như thế nào?
3. Khi nào nên dùng Split?
4. Grok named capture có vai trò gì?
5. Built-in pattern IP, HTTPDATE và NUMBER nhận diện dữ liệu gì?
6. Vì sao nên dùng ^ và $ trong pattern khi cần match toàn chuỗi?
7. pattern_definitions dùng để làm gì?
8. Dissect có tự chuyển chuỗi số thành integer không?
9. Vì sao delimiter của Dissect cần ổn định?
10. separator của Split được hiểu như regex hay literal?
11. Vì sao cần foreach khi trim từng phần tử array?
12. lowercase, uppercase, trim và gsub giải quyết việc gì?
13. Vì sao cần convert status và duration sang kiểu số?
14. Date processor dùng để làm gì?
15. ignore_missing khác ignore_failure như thế nào?
16. on_failure xử lý lỗi processor ra sao?
17. _simulate có ghi document vào index không?
18. Pipeline có tự xử lý lại document cũ không?
19. Vì sao cần giữ raw message?
20. Cần kiểm tra gì trước khi đưa Grok/Dissect/Split vào production?

**Đáp án định hướng:**

1. Trước khi document được index.
2. Grok dùng regex pattern; Dissect dùng delimiter cố định.
3. Khi một field chứa danh sách được phân cách và cần chuyển thành array.
4. Đưa phần match vào field có tên xác định.
5. IP, HTTP date và số.
6. Để kiểm tra toàn bộ chuỗi, tránh match một phần ngoài ý muốn.
7. Định nghĩa regex pattern riêng để tái sử dụng.
8. Không; cần convert processor hoặc type conversion trong Grok.
9. Vì Dissect phụ thuộc delimiter và thứ tự trường.
10. Regex.
11. Vì trim cần chạy trên từng giá trị trong array.
12. Chuẩn hóa casing, khoảng trắng đầu/cuối và thay thế pattern.
13. Để range query, aggregation và phép tính có kiểu đúng.
14. Parse chuỗi thời gian thành field date.
15. Missing bỏ qua field thiếu; ignore_failure bỏ qua lỗi processor.
16. Chạy các processor handler khi bước xử lý thất bại.
17. Không; nó chỉ trả kết quả mô phỏng.
18. Không; cần reindex qua pipeline.
19. Để debug, audit và cập nhật parser.
20. Format, pattern, delimiter, mapping, lỗi, simulate, bulk errors, throughput và kế hoạch rollback.

## 16. Ghi nhớ

**Grok dùng regex để parse format linh hoạt; Dissect tách theo delimiter cố định; Split biến một chuỗi danh sách thành array.** Sau khi tách, dùng lowercase, trim, gsub, convert và date để chuẩn hóa field trước khi index.

Pipeline chạy theo thứ tự nên cần thiết kế theo dependency của field. Kiểm tra với _simulate, xử lý field thiếu và parse failure có chủ đích, giữ raw input để điều tra, khai báo mapping tường minh và theo dõi lỗi ở từng bulk item. Khi parser thay đổi, dữ liệu cũ chỉ được xử lý lại qua một quy trình reindex được kiểm soát. Trong Java/Spring Data Elasticsearch, quản lý pipeline như một phần của schema/deployment và giữ business service tập trung vào gửi document cùng kiểm tra kết quả ingest.

