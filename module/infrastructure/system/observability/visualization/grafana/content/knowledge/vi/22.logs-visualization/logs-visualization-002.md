# Phân biệt lọc nhãn nguồn với lọc nội dung hoặc trường log trong Grafana

## 1. Vì sao cần phân biệt ba cách lọc log?

Khi điều tra dịch vụ `checkout`, người trực mở Grafana Explore với Loki và muốn tìm các lỗi timeout trong production. Có ít nhất ba câu hỏi khác nhau:

1. **Log thuộc dịch vụ/môi trường nào?** — chọn đúng nhóm log streams bằng các **stream labels** như `service_name`, `environment`, `cluster`.
2. **Dòng log có chứa nội dung gì?** — tìm chuỗi `timeout` hoặc một mẫu văn bản trong **raw log line**.
3. **Trường dữ liệu trong log có giá trị nào?** — parse JSON/logfmt để lọc `level="error"`, `status_code >= 500` hoặc `duration > 1s`.

Ba cách lọc này không tương đương. Dùng nhầm vị trí có thể khiến query không có kết quả, quét quá nhiều dữ liệu hoặc trả về một tập log sai ý nghĩa. Ví dụ, `level="error"` đặt trong stream selector chỉ hoạt động nếu `level` thật sự là **stream label**; nếu `level` chỉ nằm trong JSON message, cần parse trước rồi lọc trường.

Bài học thuộc chương **Hiển thị log** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **stream selector** với **line filter** và **filter trên trường đã parse** trong LogQL.
2. Hiểu stream labels dùng để xác định log stream và hỗ trợ chọn dữ liệu qua index; biết vì sao label cardinality cao gây tốn kém.
3. Dùng đúng các toán tử `=`, `!=`, `=~`, `!~` trong stream selector; phân biệt chúng với `|=`, `!=`, `|~`, `!~` trong line filtering.
4. Lọc nội dung raw bằng chuỗi literal/regex, sau đó parse JSON, logfmt, regexp hoặc pattern để lọc field có ý nghĩa.
5. Đặt pipeline theo thứ tự hợp lý để thu hẹp dữ liệu sớm, giảm chi phí parser và tránh loại bỏ log quan trọng.
6. Phân biệt **stream labels**, **parsed labels**, **structured metadata** và field hiển thị trong Grafana.
7. Dùng Grafana Explore, Label browser, Logs view, variables và Query inspector để kiểm tra query sau nội suy.
8. Chẩn đoán No data, parse errors, field name mismatch, case sensitivity và selector sai.

> **Quy tắc nhớ:** Stream selector trả lời **“chọn stream nào?”**; line filter trả lời **“dòng log có chứa/không chứa nội dung nào?”**; parser và parsed-field filter trả lời **“trường bên trong dòng log có giá trị gì?”**. Hãy chọn đúng lớp trước khi viết LogQL.

## 2. Mô hình dữ liệu log trong Loki

Loki không tổ chức dữ liệu giống một cơ sở dữ liệu quan hệ với mọi trường JSON đều có index. Một log entry thường gồm:

- **Timestamp:** thời điểm log được ghi nhận/đưa vào hệ thống theo pipeline.
- **Log line:** nội dung dòng log, có thể là text, JSON, logfmt hoặc định dạng khác.
- **Stream labels:** tập nhãn gắn với stream; tổ hợp nhãn xác định một stream và được Loki dùng để lập chỉ mục/chọn dữ liệu.
- **Structured metadata** (nếu triển khai bật và nguồn hỗ trợ): metadata gắn với entry nhưng không phải stream label được index theo cách thông thường.

Ví dụ hai dòng log có thể thuộc cùng một stream:

```json
{"timestamp":"2026-12-08T03:10:00Z","level":"info","status_code":200,"message":"request completed","duration":"32ms"}
{"timestamp":"2026-12-08T03:10:02Z","level":"error","status_code":503,"message":"payment upstream timeout","duration":"1.25s"}
```

Và stream labels gắn với chúng có thể là:

```text
service_name="checkout"
environment="prod"
cluster="cluster-a"
namespace="commerce"
```

Trong ví dụ, `service_name`, `environment`, `cluster`, `namespace` là **stream labels**; `level`, `status_code`, `message`, `duration` là **field trong JSON log line**. Nếu ingestion pipeline không chủ động đưa `level` thành stream label, selector `{level="error"}` sẽ không chọn log dựa trên JSON key ấy.

### 2.1. Ba lớp lọc trên cùng một dòng

```mermaid
flowchart TD
    A[Loki log data]
    B[Stream labels<br/>service, environment, cluster]
    C[Raw log line<br/>JSON / logfmt / text]
    D[Stream selector<br/>{service_name="checkout"}]
    E[Line filter<br/>|= "timeout"]
    F[Parser<br/>| json]
    G[Parsed field filter<br/>| level="error"<br/>| status_code >= 500]
    H[Matching log entries]
    A --> B --> D
    A --> C --> E --> F --> G
    D --> E
    G --> H
```

Trên thực tế LogQL xử lý selector để xác định streams trước, rồi thực hiện pipeline trên các entries được chọn. Sơ đồ thể hiện **vai trò logic**, không phải toàn bộ chi tiết nội bộ của query engine.

### 2.2. Bảng phân biệt nhanh

| Lớp | Dữ liệu được xét | Ví dụ | Có phải stream index label? |
|---|---|---|---|
| **Stream selector** | Labels gắn với log stream | `{service_name="checkout", environment="prod"}` | Có, đối với stream labels được cấu hình/index |
| **Line filter** | Nội dung raw của log line | Lọc raw line có chứa `timeout` | Không |
| **Parsed-field filter** | Field được parser trích ra từ line | Parse JSON rồi lọc `status_code >= 500` | Không; field parser tạo trong pipeline |
| **Structured metadata filter** | Metadata gắn với entry theo cấu hình Loki | Phụ thuộc phiên bản/schema và cách truy vấn | Không phải stream index label thông thường |

## 3. Stream labels: chọn đúng nhóm log streams

### 3.1. Stream selector là phần bắt đầu của LogQL query

Một LogQL log query thường bắt đầu bằng **stream selector** trong dấu ngoặc nhọn:

```logql
{service_name="checkout", environment="prod"}
```

Query chọn log streams có cả hai labels phù hợp. Các matcher phổ biến:

| Matcher | Ý nghĩa | Ví dụ |
|---|---|---|
| `=` | Bằng chính xác | `service_name="checkout"` |
| `!=` | Không bằng chính xác | `environment!="staging"` |
| `=~` | Khớp regular expression | `service_name=~"checkout|payment"` |
| `!~` | Không khớp regular expression | `cluster!~"dev-.*"` |

Có thể kết hợp nhiều matcher:

```logql
{service_name="checkout", environment="prod", cluster=~"cluster-a|cluster-b"}
```

Đây là bộ lọc theo **nhãn stream**, không đọc nội dung JSON. Nếu log line có chuỗi `"environment":"prod"` nhưng stream không có label `environment`, matcher này không tự đọc JSON để tìm giá trị.

### 3.2. Điều kiện selector không được để trống tùy tiện

Loki yêu cầu stream selector có ít nhất một matcher đủ điều kiện để tránh chọn toàn bộ streams. Một matcher chỉ dùng regex khớp mọi giá trị hoặc biểu thức có thể khớp chuỗi rỗng không phải cách thu hẹp dữ liệu an toàn. Khi bắt đầu query, nên chọn một label có tập giá trị hợp lý như `service_name`, `namespace` hoặc `environment`.

Ví dụ:

```logql
{service_name=~".+"}
```

Selector này yêu cầu `service_name` có giá trị không rỗng, nhưng vẫn có thể chọn **rất nhiều streams**. Không nên dùng nó như selector mặc định cho một truy vấn production rộng nếu chưa có lý do và giới hạn time range.

### 3.3. Chọn label có cardinality hợp lý

**Cardinality** là số lượng giá trị khác nhau và số tổ hợp label values tạo thành các streams. Nếu thêm label có giá trị gần như riêng cho mỗi log entry, số stream có thể tăng mạnh, làm index, memory và hoạt động ingestion/query tốn kém.

| Thuộc tính | Có nên dùng làm stream label? | Lý do |
|---|---|---|
| `service_name` | Thường phù hợp | Số dịch vụ hữu hạn, cần lọc thường xuyên |
| `environment` | Thường phù hợp | Tập giá trị nhỏ: prod/staging/dev |
| `cluster` | Thường phù hợp | Tập cluster quản lý được |
| `namespace` | Thường phù hợp | Hữu ích để phân vùng workload |
| `region` | Tùy hệ thống | Thường có số vùng hữu hạn |
| `level` | Tùy workload/schema | Có thể ít giá trị, nhưng chỉ nên gắn nếu ingestion và nhu cầu truy vấn phù hợp |
| `pod` | Cần cân nhắc | Pod churn cao có thể tạo nhiều streams |
| `request_id` | Không nên | Gần như duy nhất cho mỗi request |
| `trace_id` | Không nên | Cardinality rất cao, phù hợp field/structured metadata |
| `user_id` | Không nên | Cardinality cao và có thể nhạy cảm |
| Raw URL có ID | Không nên | Nhiều giá trị và dễ làm tăng cardinality |

Không có một ngưỡng cardinality chung phù hợp cho mọi Loki deployment. Quyết định cần dựa trên số streams, ingestion rate, storage/index schema, workload và hướng dẫn vận hành của hệ thống.

### 3.4. Vì sao không nên đẩy mọi JSON key thành label?

Giả sử mỗi request có JSON:

```json
{"service":"checkout","request_id":"req-10001","trace_id":"4a7d1c9b","user_id":"u-827","status_code":503}
```

Nếu đưa `request_id`, `trace_id` và `user_id` thành stream labels, gần như mỗi request có thể tạo tổ hợp label riêng. Loki sẽ phải quản lý lượng streams rất lớn. Thay vào đó:

- Giữ `service`, `environment`, `cluster` làm labels khi phù hợp;
- Giữ `request_id`, `trace_id`, `user_id` trong log line hoặc structured metadata theo chính sách;
- Dùng parser/field filter để tìm các ID cụ thể khi cần điều tra;
- Chỉ đưa một field thành label khi cardinality và lợi ích truy vấn đã được đánh giá.

## 4. Line filters: lọc nội dung raw của log line

### 4.1. Tìm chuỗi literal

Toán tử `|=` lọc những dòng có chứa một chuỗi:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

Query này chọn streams checkout/prod trước, sau đó giữ lại những dòng có chuỗi literal `timeout`. Nó **không yêu cầu JSON parser** và không kiểm tra field `message` riêng biệt.

Line filter literal thường phân biệt chữ hoa/thường. Nếu log ghi `Timeout` hoặc `TIMEOUT` thì `|= "timeout"` có thể không khớp. Dùng regex không phân biệt hoa thường khi phù hợp:

```logql
{service_name="checkout", environment="prod"} |~ "(?i)timeout"
```

### 4.2. Loại trừ chuỗi literal

Toán tử `!=` ở pipeline line filter loại những dòng có chứa chuỗi:

```logql
{service_name="checkout", environment="prod"} != "health check"
```

Đây là **line filter**, khác với `environment!="staging"` trong stream selector. Vị trí của toán tử quyết định loại dữ liệu được xét:

- Trong `{...}`: so sánh **stream label**.
- Sau selector, trong pipeline: so sánh **raw log line**.

### 4.3. Regex line filter

`|~` giữ những dòng khớp regular expression:

```logql
{service_name="checkout"} |~ "(?i)timeout|deadline exceeded|connection reset"
```

`!~` loại những dòng khớp regex:

```logql
{service_name="checkout"} !~ "(?i)health|heartbeat"
```

Regex mạnh nhưng có thể tốn CPU hơn chuỗi literal đơn giản, nhất là khi phạm vi streams/time range rộng. Nếu chỉ tìm một chuỗi cố định, ưu tiên `|=` hoặc `!=` khi đáp ứng yêu cầu.

### 4.4. Line filter không hiểu cấu trúc JSON

Ví dụ hai dòng:

```json
{"level":"error","message":"request failed"}
{"level":"info","message":"the word error appears in documentation"}
```

Query:

```logql
{service_name="checkout"} |= "error"
```

có thể trả về **cả hai dòng**, vì chuỗi `error` xuất hiện trong nội dung. Nếu yêu cầu là **field `level` có giá trị chính xác `error`**, phải parse:

```logql
{service_name="checkout"} | json | level="error"
```

Đây là khác biệt cốt lõi giữa **tìm từ trong dòng** và **lọc theo trường dữ liệu**.

## 5. Parsed-field filters: lọc trường sau khi parse

### 5.1. Parse JSON rồi lọc field

Giả sử log line:

```json
{"level":"error","status_code":503,"duration":"1.25s","message":"payment upstream timeout","trace_id":"4a7d1c9be60f4ab2bf627e931eab17d0"}
```

Query:

```logql
{service_name="checkout", environment="prod"}
  | json
  | level="error"
  | status_code >= 500
  | duration > 1s
```

Pipeline này:

1. Chọn streams checkout/prod;
2. Parse JSON fields;
3. Chỉ giữ entry có `level` bằng `error`;
4. Giữ `status_code` từ 500 trở lên;
5. Giữ duration lớn hơn 1 giây.

`level`, `status_code` và `duration` ở đây là **nhãn/field tạm được trích trong pipeline**, không tự trở thành indexed stream labels. Chúng có thể được dùng để lọc entries sau parser nhưng không nên đưa vào selector trước `| json` trừ khi ingestion đã thực sự tạo stream labels cùng tên.

### 5.2. So sánh string và numeric

Sau parser, kiểu lọc phụ thuộc field value và cú pháp LogQL:

```logql
{service_name="checkout"} | json | level="error"
```

So sánh chuỗi chính xác `level`.

```logql
{service_name="checkout"} | json | status_code >= 500
```

So sánh số khi `status_code` được parse thành giá trị số phù hợp.

```logql
{service_name="checkout"} | json | duration > 1s
```

So sánh duration nếu parser trích giá trị có dạng thời lượng được LogQL hỗ trợ. Nếu log lưu `duration_ms` dạng số millisecond, hãy so với ngưỡng numeric đúng miền, ví dụ `duration_ms > 1000`. **Không so 1.25 (seconds) với 1000 (milliseconds)** khi chưa chuyển đổi.

### 5.3. Logfmt parser

Với log dạng logfmt:

```text
ts=2026-12-08T03:10:02Z level=error service=checkout status=503 duration=1.25s msg="payment upstream timeout"
```

Có thể dùng:

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | level="error"
  | status >= 500
  | duration > 1s
```

`logfmt` trích các key/value từ dòng; các filter phía sau làm việc trên field đã parse. Nếu ingestion đã đưa `level` thành stream label, có thể chọn bằng selector; nếu không, cần parser.

### 5.4. JSON key lồng nhau hoặc tên field đặc biệt

JSON có thể chứa:

```json
{
  "service": "checkout",
  "http": {
    "status_code": 503,
    "route": "/api/payments"
  },
  "duration_ms": 1250
}
```

Parser có thể chuẩn hóa hoặc tạo tên field cho các key lồng nhau/đặc biệt theo quy tắc của Loki. Đừng đoán field name sau parse. Trong Grafana Explore, kiểm tra **detected fields/parsed labels** hoặc thử một query nhỏ, rồi dùng chính tên đã được trích.

Nếu schema thay đổi giữa các phiên bản ứng dụng, một phần logs có thể không có `http.status_code` hoặc dùng key khác. Query cần xử lý sự khác biệt một cách có chủ đích, thay vì mặc định mọi dòng đều có đủ field.

## 6. Các parser phổ biến và khi nào sử dụng

| Parser | Đầu vào phù hợp | Dùng khi | Điều cần chú ý |
|---|---|---|---|
| `json` | JSON object trong log line | Ứng dụng log structured JSON | Key lồng nhau, kiểu string/number, parse errors |
| `logfmt` | Key=value | Log dạng logfmt | Quoting, spaces, key thiếu |
| `regexp` | Văn bản theo mẫu regex | Log legacy hoặc format tùy chỉnh | Cần named captures; regex phức tạp tốn chi phí |
| `pattern` | Dòng có cấu trúc ổn định | Access log hoặc log text có các phần cố định | Mẫu phải khớp cấu trúc thật; dùng wildcard có chủ đích |

### 6.1. Regexp parser với named capture

Ví dụ access log giả định:

```text
2026-12-08T03:10:02Z POST /api/payments 503 1.25s
```

Có thể trích các trường với regexp parser:

```logql
{service_name="checkout"}
  | regexp "^(?P<ts>\\S+) (?P<method>\\S+) (?P<path>\\S+) (?P<status>[0-9]{3}) (?P<duration>\\S+)$"
  | status >= 500
```

Các named captures `method`, `path`, `status`, `duration` được tạo từ dòng. Biểu thức phải khớp **format thực tế**; nếu access log có dấu ngoặc kép, IPv6, query string hoặc khoảng trắng khác, cần điều chỉnh và kiểm thử.

### 6.2. Pattern parser

Với dòng log có cấu trúc cố định, `pattern` có thể dễ đọc hơn regex:

```logql
{service_name="checkout"}
  | pattern "<_> <method> <path> <status> <duration>"
  | status >= 500
```

Mẫu trên là **minh họa** cho một dòng gồm timestamp, method, path, status, duration. `<_>` bỏ qua một phần. Hãy so khớp đúng số trường và delimiter của log thật; không dùng pattern này cho JSON hay logfmt.

### 6.3. Parser không sửa log gốc

Parser trích field để lọc/hiển thị trong query; nó không thay đổi nội dung log line đã lưu trong Loki. Nếu parser không khớp, dòng có thể vẫn tồn tại nhưng field mong đợi không xuất hiện hoặc có parse error. **Không coi việc field không xuất hiện là bằng chứng nội dung gốc không có dữ liệu.**

## 7. Structured metadata: field bổ sung nhưng không phải stream label

Một số cấu hình Loki hỗ trợ **structured metadata** để lưu metadata đi kèm log entry mà không biến từng giá trị thành stream label. Ví dụ trace ID, pod ID hoặc metadata khác có thể được gắn theo cơ chế này tùy schema, version và ingestion pipeline.

Điểm cần nhớ:

- Structured metadata **không phải** stream label nằm trong index theo cách thông thường.
- Một số phiên bản/cấu hình cho phép truy vấn metadata như các field/labels trong LogQL pipeline.
- Không nên giả định mọi deployment Loki đều hỗ trợ cùng cách ingestion, tên field hoặc cú pháp truy vấn metadata.
- Dùng structured metadata để giữ context có cardinality cao có thể phù hợp hơn việc tạo stream label cho từng giá trị, nhưng vẫn phải xem dung lượng, chính sách và khả năng query.

Nếu cần lọc `trace_id`, trước tiên xác định nó đang ở đâu:

1. **Trong raw JSON:** dùng `| json` rồi filter field;
2. **Trong structured metadata:** dùng cơ chế filter được phiên bản/schema hỗ trợ;
3. **Là stream label:** có thể dùng selector, nhưng cần đánh giá cardinality và tác động index.

Đừng viết `{trace_id="..."}` chỉ vì thấy `trace_id` trong log line; selector chỉ xét **stream labels**.

## 8. Thứ tự pipeline: lọc sớm, parse khi cần

### 8.1. Một pipeline dễ hiểu và hiệu quả

Thông thường, thứ tự nên là:

1. **Stream selector** đủ hẹp;
2. **Line filter** literal đơn giản nếu có;
3. **Parser** phù hợp với định dạng;
4. **Parsed-field filters**;
5. Các bước format/unwrap/aggregate nếu mục tiêu cần.

Ví dụ:

```logql
{service_name="checkout", environment="prod"}
  |= "payment"
  |= "timeout"
  | json
  | level="error"
  | status_code >= 500
```

Lọc raw line chứa `payment` và `timeout` trước khi parse JSON giúp giảm số entries cần parser xử lý, miễn là chuỗi đó thật sự có trong dòng log.

### 8.2. Tránh parse toàn bộ dữ liệu rồi mới thu hẹp

Query:

```logql
{service_name=~".+"}
  | json
  | level="error"
  | message=~".*timeout.*"
```

có thể phải xét một phạm vi streams rất rộng và parse nhiều dòng. Nếu biết môi trường/service, nên thu hẹp selector và time range trước:

```logql
{service_name="checkout", environment="prod"}
  |= "timeout"
  | json
  | level="error"
```

Tuy nhiên, không thêm line filter nếu message cần tìm **không nhất thiết xuất hiện nguyên văn** trong raw line. Tối ưu không được làm thay đổi kết quả mong muốn.

### 8.3. Line filter trước parser không phải quy tắc tuyệt đối

Nếu nội dung cần tìm là một field JSON đã được escape, chuẩn hóa hoặc có nhiều dạng biểu diễn, raw literal filter có thể bỏ sót. Ví dụ muốn tìm `status_code >= 500`, lọc chuỗi `"status_code":5` có thể bỏ qua khoảng trắng, thứ tự field hoặc format khác. Trong trường hợp đó, parse JSON rồi lọc field là chính xác hơn, dù tốn chi phí parser.

**Ưu tiên đúng nghĩa trước tối ưu.** Sau đó đo query cost và chọn cách thu hẹp không làm mất dữ liệu.

## 9. Cú pháp dễ nhầm: cùng ký hiệu nhưng khác vị trí

| Vị trí | Toán tử | Ví dụ | Đối tượng được so sánh |
|---|---|---|---|
| Selector `{...}` | `=` | `{environment="prod"}` | Stream label |
| Selector `{...}` | `!=` | `{environment!="dev"}` | Stream label |
| Selector `{...}` | `=~` | `{service_name=~"checkout|payment"}` | Stream label bằng regex |
| Selector `{...}` | `!~` | `{cluster!~"dev-.*"}` | Stream label bằng regex phủ định |
| Pipeline line filter | Literal matcher | Lọc dòng có chứa `timeout` | Raw log line |
| Pipeline line filter | Regex matcher | Lọc dòng theo mẫu regex | Raw log line |
| Parsed-label filter | Field equality | Sau JSON parser: `level="error"` | Field sau parser |
| Parsed-label filter | Numeric/duration comparison | Sau JSON parser: `status_code >= 500` | Field số/duration phù hợp |

Ví dụ dễ nhầm:

```logql
{level="error"}
```

chỉ đúng nếu `level` là **stream label**. Nếu `level` chỉ có trong JSON:

```logql
{service_name="checkout"} | json | level="error"
```

mới là cách lọc field JSON. Đặt đúng tên field nhưng sai lớp vẫn là query sai.

## 10. Grafana Explore: tìm labels, nội dung và parsed fields

### 10.1. Bắt đầu với Loki data source

1. Mở **Explore** trong Grafana.
2. Chọn đúng **Loki data source** và organization/tenant theo quyền.
3. Chọn khoảng thời gian đủ hẹp để điều tra; với sự cố lịch sử, ưu tiên khoảng absolute đã xác nhận.
4. Mở **Label browser/Builder** (tên giao diện tùy phiên bản) để xem stream labels và các giá trị thực có thể chọn.
5. Chọn `service_name`/`environment`/`cluster` phù hợp; chạy query selector trước.
6. Chuyển sang Logs view và kiểm tra raw line.
7. Thêm line filter `|= "timeout"` hoặc regex khi cần.
8. Nếu cần lọc `level`/`status_code`/`duration`, thêm parser rồi kiểm tra **detected/parsed fields**.
9. Thêm field filter sau parser và so kết quả với raw log.
10. Dùng **Query inspector** để xem query thực sau nội suy, lỗi, thời gian và dữ liệu trả về theo khả năng phiên bản.

### 10.2. Label browser không phải danh sách mọi JSON field

Label browser chủ yếu giúp khám phá **stream labels** mà Loki index có thể liệt kê. Nó không nhất thiết hiển thị mọi JSON key hoặc mọi structured metadata field.

Trong Logs view, một field `level` xuất hiện ở phần detected fields **không có nghĩa** nó là stream label. Để xác định:

- Thử selector `{level="error"}` trong một query hẹp và kiểm tra nguồn/schema; nếu không đúng, đừng tiếp tục dựa vào nó.
- Thử `| json | level="error"` nếu field nằm trong JSON.
- Kiểm tra cấu hình ingestion và label browser nếu muốn xác định field có được gắn thành stream label hay không.

### 10.3. Logs view và Table view

Logs view phù hợp đọc từng dòng, timestamp, severity và nội dung. Table view/field columns có thể giúp xem các parsed fields như `status_code`, `duration`, `trace_id` theo cột, tùy visualization và version.

Không nhầm cột được Grafana hiển thị từ parser với label có index ở Loki. Một cột trong Table chỉ chứng minh **query result có field đó**, không chứng minh nó được dùng trong stream selector.

## 11. Grafana variables và Multi-value

Dashboard thường có variables `service`, `environment` hoặc `cluster` để tái sử dụng panel.

### 11.1. Variable gắn với stream labels

Ví dụ dashboard variables:

```text
service: checkout, payment, catalog
environment: prod, staging
```

Nếu label thực ở Loki là `service_name` và `environment`, query có thể là:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
  |= "timeout"
```

`:regex` là formatter của **Grafana variable interpolation**, không phải toán tử LogQL. Nó giúp nội suy nhiều values theo regex. Chỉ dùng khi variable values và regex escaping phù hợp.

Nếu variable chỉ chọn một giá trị và muốn exact match, có thể dùng matcher `=` với cách nội suy tương ứng đã kiểm tra. Đừng dùng `=` với chuỗi nhiều values như `checkout|payment` rồi kỳ vọng selector hiểu thành OR.

### 11.2. Variable lọc parsed field

Giả sử `level` là JSON field, không phải stream label:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
  | json
  | level=~"${level:regex}"
```

Selector thu hẹp service/environment trước. Parser trích `level`; filter cuối dùng variable `level` để lọc **parsed field**.

### 11.3. Include All và custom All value

Nếu `service` có lựa chọn All, cách nội suy có thể tạo regex wildcard hoặc custom value. Kiểm tra query sau interpolation; không giả định literal `All` là service name hoặc `.*` luôn phù hợp với mọi matcher. Selector rộng có thể chọn lượng dữ liệu rất lớn.

### 11.4. Không để biến làm hỏng regex hoặc query

Giá trị service có ký tự đặc biệt, dấu chấm, dấu gạch hoặc ngoặc cần được escape đúng cho regex. Khi dùng biến trong **line filter literal**, không mặc định formatter regex là formatter phù hợp. Khi dùng trong parser field string comparison, kiểm tra quoting và giá trị thực.

Không cho người dùng nhập một đoạn LogQL tự do vào variable rồi nối thẳng vào query nếu không có kiểm soát; đó có thể tạo query rộng, tốn tài nguyên hoặc vượt scope dự kiến. Data source và tenant permissions vẫn phải enforce ở backend.

## 12. Filter trên trường đã parse khác tìm chuỗi trong nội dung

Xét ba log lines:

```json
{"level":"error","message":"payment timeout","status_code":503}
{"level":"info","message":"the word error appears in a guide","status_code":200}
{"level":"error","message":"payment rejected","status_code":402}
```

Các query sau trả những tập kết quả khác nhau:

**A. Tìm literal `error` ở bất kỳ vị trí nào:**

```logql
{service_name="checkout"} |= "error"
```

Có thể trả dòng 1, 2 và 3, vì cả ba đều chứa chữ `error` ở đâu đó trong JSON.

**B. Lọc field `level` bằng `error`:**

```logql
{service_name="checkout"} | json | level="error"
```

Trả dòng 1 và 3; dòng 2 bị loại vì `level="info"`.

**C. Chỉ lỗi HTTP 5xx:**

```logql
{service_name="checkout"} | json | status_code >= 500
```

Chỉ trả dòng 1; dòng 3 là HTTP 402, dù `level` vẫn là error.

**D. Chỉ lỗi 5xx có nội dung timeout:**

```logql
{service_name="checkout"} |= "timeout" | json | level="error" | status_code >= 500
```

Chỉ trả dòng 1. Đây là kết hợp **raw line filter** với **parsed field filters**.

## 13. Kiểm tra parse errors và field không đồng nhất

### 13.1. JSON không hợp lệ

Log stream có thể chứa:

```text
{"level":"error","status_code":503,"message":"timeout"}
not-json: upstream failed
{"level":"info","status_code":200,"message":"ok"}
```

`| json` không thể parse mọi dòng trong stream. Khi parser thất bại, Loki có thể gắn nhãn lỗi nội bộ như `__error__` cho entry tương ứng. Hành vi và chi tiết có thể phụ thuộc parser/version.

Quy trình:

1. Chạy query với selector hẹp và `| json` để quan sát những dòng lỗi parse.
2. Kiểm tra log producer có format trộn hay deploy vừa đổi schema không.
3. Nếu cần lọc các entry parse thành công, dùng filter trên `__error__` theo cú pháp/behavior của phiên bản, ví dụ:

```logql
{service_name="checkout"} | json | __error__=""
```

4. Không lọc bỏ parser errors ngay từ đầu nếu mục tiêu là phát hiện log format bị hỏng; làm vậy có thể che mất sự cố ingestion/application logging.

### 13.2. Field vắng mặt hoặc kiểu dữ liệu đổi

Một số log có `status_code` là number, số khác là string hoặc không có field. Một số dòng dùng `duration_ms`, dòng khác dùng `duration`. Khi đó:

- Filter numeric có thể không áp dụng được như mong đợi cho mọi dòng;
- Field thiếu không đồng nghĩa giá trị 0;
- Parser có thể tạo error label hoặc không tạo field;
- Query có thể trả ít dòng hơn khi field filter được áp.

Hãy xác minh schema version và chuẩn hóa logging ở ứng dụng/collector nếu có thể. Đừng biến field thiếu thành 0 trong dashboard nếu 0 không có nghĩa nghiệp vụ.

### 13.3. JSON key đặc biệt

Các key như `http.status_code`, `http-status` hoặc key có khoảng trắng có thể được chuẩn hóa tên khi parser tạo labels. Cách biểu diễn alias/truy xuất phụ thuộc LogQL parser và version. Dùng Explore để xem field name thật, hoặc chuẩn hóa tên field từ phía producer thành các key dễ query như `http_status_code`.

## 14. Structured metadata và ingestion pipeline

### 14.1. Chọn nơi lưu field theo cách sử dụng

| Loại dữ liệu | Nơi lưu thường phù hợp | Lý do |
|---|---|---|
| service/environment/cluster | Stream labels | Cần lọc thường xuyên, cardinality quản lý được |
| level | Stream label hoặc JSON/metadata tùy workload | Tập giá trị nhỏ; quyết định theo ingestion/index strategy |
| status_code | JSON field hoặc metadata | Dùng phân tích/filter, tránh tạo streams thừa nếu không cần |
| duration | JSON field/structured metadata | Cần numeric/duration filter và thống kê |
| trace_id/request_id | JSON field hoặc structured metadata | Cardinality cao, dùng để drilldown |
| user/customer identifier | Field được kiểm soát theo chính sách | Nhạy cảm và cardinality cao |

Không có một cấu hình duy nhất cho mọi tổ chức. Cần cân bằng **khả năng lọc nhanh, cardinality, chi phí lưu trữ, quyền riêng tư và cách vận hành**.

### 14.2. Ingestion pipeline ảnh hưởng stream labels

Promtail/Alloy/agent/collector hoặc pipeline khác có thể:

- Gắn stream labels từ resource attributes;
- Parse JSON/logfmt trước khi ghi;
- Chọn một số field thành labels;
- Đưa metadata khác vào structured metadata;
- Bỏ hoặc chuẩn hóa field nhạy cảm.

Do đó, cùng một log JSON nhưng hai môi trường ingestion khác nhau có thể cho **stream labels và parsed fields khác nhau**. Hãy xem dữ liệu thực trong Loki thay vì giả định nội dung JSON tự trở thành labels.

### 14.3. Cardinality là quyết định ở ingestion, không phải chỉ ở Grafana

Một query có selector `{service_name="checkout"}` có thể nhanh vì label đã được index. Nhưng nếu ingestion tạo hàng triệu stream theo `trace_id`, ngay cả khi dashboard không dùng label đó, hệ thống vẫn phải chịu chi phí từ schema ingestion. **Sửa query ở Grafana không chữa được cardinality do ingestion tạo ra.**

Khi muốn thêm label mới, đánh giá số giá trị và số tổ hợp streams trước, thử trong môi trường kiểm soát, theo dõi Loki metrics/limits và quy trình vận hành.

## 15. Hiệu năng query: chọn stream trước, lọc line và parse sau

### 15.1. Một thứ tự tốt cho truy vấn timeout

```logql
{service_name="checkout", environment="prod", cluster="cluster-a"}
  |= "timeout"
  | json
  | level="error"
  | status_code >= 500
```

Lý do:

- Selector chọn streams có phạm vi phù hợp từ index;
- Literal filter loại nhanh các lines không chứa `timeout`;
- Parser chỉ xử lý phần còn lại;
- Parsed field filters áp dụng logic nghiệp vụ chính xác.

### 15.2. Time range quan trọng không kém selector

Một selector hợp lý nhưng time range 30 ngày có thể quét lượng log rất lớn. Khi điều tra:

1. Chọn khoảng thời gian ban đầu ngắn quanh alert;
2. Chọn service/environment/cluster;
3. Chạy selector trước để xác nhận có dữ liệu;
4. Thêm literal filter hoặc parser field filter;
5. Mở rộng time range nếu bằng chứng cho thấy cần thiết.

### 15.3. Regex và parser có chi phí

- Dùng literal `|=` khi có thể;
- Tránh regex quá phức tạp trên hàng triệu entries;
- Không parse JSON nếu chỉ cần tìm một substring đơn giản;
- Không dùng selector rộng `service_name=~".+"` khi đã biết service;
- Không lấy toàn bộ logs rồi mới lọc bằng Grafana transformations; lọc ở Loki query nếu mục tiêu là giảm dữ liệu trả về;
- Kiểm tra query stats/inspector và giới hạn Loki theo khả năng version.

### 15.4. Filter sớm nhưng không làm mất kết quả

Nếu query yêu cầu field `status_code >= 500`, một line filter `|= "500"` có thể tăng tốc nhưng có thể **bỏ sót**:

- JSON không có khoảng trắng hoặc có cách escape khác;
- Một field khác chứa 500 trong khi status không phải 500;
- Status 502/503/504 không khớp chuỗi cụ thể `"500"`;
- Format log khác nhau.

Tối ưu phải dựa trên **định dạng log được xác nhận** và phải test đối chứng với query chính xác.

## 16. Từ log query sang metric query: không nhầm loại kết quả

Một log query trả về **entries**; metric query từ logs trả về **series/số tổng hợp theo cửa sổ**. Cả hai có thể dùng cùng selector và line filters, nhưng đầu ra khác.

### 16.1. Đếm log lines có timeout trong 5 phút

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Kết quả là **số log lines khớp** trong cửa sổ 5 phút tại thời điểm đánh giá. Nó không tự là số request timeout: một request có thể ghi nhiều dòng, không ghi dòng nào hoặc log bị sampling/drop.

### 16.2. Lọc field rồi thống kê

Với log JSON có `status_code`:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="prod"}
      | json
      | status_code >= 500 [5m]
  )
)
```

Đây là cách đếm **log entries có parsed status_code >=500** theo khả năng LogQL/phiên bản hỗ trợ. Cần kiểm tra query parse, field types và kết quả trên dữ liệu mẫu; không mặc định mỗi entry là một request.

### 16.3. Dùng unwrap cho numeric field

Nếu muốn tính phân phối/thống kê từ một numeric field đã parse, LogQL có các phép `unwrap` và range aggregations trong những ngữ cảnh phù hợp. Ví dụ khái niệm:

```logql
quantile_over_time(
  0.95,
  {service_name="checkout", environment="prod"}
    | json
    | unwrap duration_seconds [5m]
)
```

Chỉ dùng khi `duration_seconds` thật sự là numeric field tính bằng **seconds**, log lines có dữ liệu nhất quán và query syntax được phiên bản hỗ trợ. Kết quả là **ước lượng phân vị của những log entries được chọn**, không tự là p95 latency của toàn bộ HTTP requests nếu logs không đại diện đủ population.

## 17. Kết hợp Grafana variables, transformations và dashboard

### 17.1. Variables phải phản ánh label thực

Một dashboard có thể dùng biến hiển thị `Checkout API` nhưng value thật là `checkout`. Query cần dùng **value** đúng với label Loki. Nếu label thực là `app` chứ không phải `service_name`, selector phải theo schema thật.

### 17.2. Transformations không thay thế lọc ở Loki

Nếu panel nhận 100.000 log entries rồi dùng transformation lọc các hàng có `level=error`, dữ liệu vẫn phải được truy vấn/truyền về trước khi transformation áp dụng. Nếu mục tiêu là giảm scan/response, hãy lọc ngay trong LogQL:

```logql
{service_name="checkout", environment="prod"}
  | json
  | level="error"
```

Transformations phù hợp cho **định dạng/ghép kết quả nhỏ** hoặc tính toán trình bày, không nên là lớp lọc đầu tiên cho khối log lớn.

### 17.3. Table view với parsed fields

Một Logs panel hoặc Table có thể hiển thị các field `timestamp`, `level`, `status_code`, `duration`, `trace_id`. Khi đặt overrides/links:

- Xác minh tên field sau parser và transformations;
- Không gọi `trace_id` là indexed label nếu nó chỉ là field;
- Đặt Unit cho `duration` đúng raw domain;
- Nếu link từ `trace_id` sang Tempo, kiểm tra ID có thật và nguồn/tenant phù hợp;
- Không đưa PII/secret vào tooltip hoặc link.

## 18. Chuyển từ Loki sang Prometheus và Tempo

Một log line timeout có thể chứa `service`, `route`, `status_code` và `trace_id`. Đây là context hữu ích để tìm metrics và trace.

### 18.1. Metrics cho xu hướng, logs cho sự kiện

- **Prometheus:** tỷ lệ 5xx, requests/s, p95 histogram, CPU/memory;
- **Loki:** từng dòng log, message, stack trace, request context;
- **Tempo:** trace và spans của một request có trace ID được export.

Đếm `timeout` logs không mặc nhiên bằng tổng HTTP 5xx metrics. Một request có thể sinh nhiều logs; một log có thể không tương ứng với request; instrumentation và sampling có thể thiếu.

### 18.2. LogQL tìm log timeout rồi lấy trace ID

```logql
{service_name="checkout", environment="prod"}
  |= "timeout"
  | json
  | level="error"
  | status_code >= 500
```

Nếu `trace_id` là field JSON, xem giá trị thực trong kết quả và dùng Data link/derived field/correlation đã được cấu hình để mở Tempo. Không cần đưa trace ID thành stream label chỉ để tạo liên kết.

### 18.3. Tempo TraceQL không phải bộ lọc log field

Ví dụ TraceQL tìm traces của service:

```traceql
{ resource.service.name = "checkout" }
```

Đây là truy vấn **trace attributes**, không phải LogQL và không tự đọc JSON fields từ Loki. Muốn mở một trace cụ thể, cần trace ID hợp lệ và liên kết được Tempo/plugin hỗ trợ.

### 18.4. Quy trình điều tra đa tín hiệu

```mermaid
flowchart TD
    A[Alert/panel: 5xx ratio tăng]
    B[Prometheus Explore<br/>kiểm tra ratio và throughput]
    C[Loki selector<br/>service + environment]
    D[Line filter<br/>timeout]
    E[JSON parser<br/>level/status_code/trace_id]
    F[Parsed field filters<br/>error + status >= 500]
    G{Có trace_id hợp lệ?}
    H[Tempo Trace view<br/>request và dependency spans]
    I[Đối chiếu kết quả<br/>không nhầm log count với request count]
    A --> B --> C --> D --> E --> F --> G
    G -->|Có, trace tồn tại và có quyền| H --> I
    G -->|Không| I
```

## 19. Bảo mật, quyền và dữ liệu nhạy cảm

### 19.1. Selector không phải ranh giới phân quyền

`{environment="prod"}` chỉ là bộ lọc query. Người dùng không được cấp hoặc mất quyền production chỉ vì sửa matcher. **Tenant isolation, data source permissions và backend authorization** phải thực thi độc lập.

### 19.2. Tránh đưa thông tin nhạy cảm thành labels

Không nên dùng `email`, `user_id`, `session_id`, `authorization` hoặc raw request URL làm stream labels. Chúng vừa có thể tạo cardinality cao vừa chứa thông tin nhạy cảm. Nếu cần điều tra một ID, giữ trong field/structured metadata theo chính sách và chỉ truy vấn bởi người có quyền.

### 19.3. Nội dung log không đáng tin cậy

Log line có thể chứa text do client/user cung cấp. Không dùng field đó làm host URL hoặc query fragment tự do trong Data link mà thiếu kiểm soát. Tránh hiển thị token, cookie, password, PII hoặc payload nhạy cảm trong Logs panel, Table, tooltip và link chia sẻ.

### 19.4. Ẩn field trên panel không bảo vệ dữ liệu backend

Grafana transformations hoặc field overrides để ẩn `user_id` không bảo đảm giá trị đã biến mất khỏi query response/Inspect/export. Phải xử lý dữ liệu ở ingestion/source và áp dụng RBAC/tenant permissions ở backend.

## 20. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
|---|---|---|
| `{level="error"}` không trả log dù JSON có level error | `level` không phải stream label | Dùng selector theo service, sau đó parse JSON và lọc field `level="error"` |
| Line filter tìm `error` trả quá nhiều dòng | Từ error xuất hiện ở bất kỳ chỗ nào trong raw line | Parse JSON và filter field `level` |
| Query `status_code >= 500` lỗi hoặc không khớp | Chưa parse, field thiếu hoặc type không phù hợp | Thêm JSON parser trước khi lọc `status_code >= 500` |
| Selector rộng và chậm | Regex label quá rộng hoặc thiếu time scope | Chọn service/environment/cluster, thu hẹp range |
| Parser chạy lâu | Parse quá nhiều entries trước khi lọc | Dùng selector và literal line filters hợp lệ trước parser |
| Không tìm thấy timeout viết hoa | Line literal phân biệt hoa/thường | Regex `(?i)timeout` nếu cần |
| JSON field tên khác dự kiến | Nested key/field normalization/schema khác | Inspect parsed fields, chuẩn hóa producer |
| Logfmt field không có | Dòng không phải logfmt hoặc quoting sai | Kiểm tra raw line và parser |
| Một số dòng biến mất sau parser filter | Field thiếu/parse error/format trộn | Quan sát raw lines và `__error__` |
| Query lọc mất một số status 503 | Dùng raw literal `"500"` thay field numeric | Parse rồi dùng `status_code >= 500` |
| `trace_id` không lọc được trong selector | Trace ID chỉ là JSON field/structured metadata | Parse/filter field hoặc dùng metadata syntax được hỗ trợ |
| Multi-value service không hoạt động | Dùng `=` với danh sách hoặc sai formatter | Xem query interpolation, dùng regex matcher phù hợp |
| Logs panel trả No data | Sai datasource/tenant/time/labels/permissions hoặc ingest | Kiểm tra từng lớp, đừng hiểu là không có lỗi |
| Table field link lấy nhầm giá trị | Nhầm raw value với parsed field/label | Xác minh output frame và data link context |
| Loki query đếm 100 timeout nhưng Prometheus có 60 lỗi | Một request nhiều log, population khác hoặc sampling | Không coi log lines là request counts |
| Field ẩn vẫn có thể xem trong Inspect | Chỉ ẩn bằng visualization | Bảo vệ ở source/tenant/RBAC |

### 20.1. Quy trình debug khi query trả No data

```mermaid
flowchart TD
    A[LogQL trả No data]
    B{Datasource, tenant,<br/>time range đúng?}
    C[Kiểm tra Loki source, quyền,<br/>absolute/relative time]
    D{Stream selector có<br/>chọn stream thật?}
    E[Kiểm tra Label browser,<br/>tên label/value và cardinality]
    F{Line filter có khớp<br/>raw log line?}
    G[Thử bỏ line filter,<br/>kiểm tra case và regex]
    H{Parser trích đúng<br/>field mong đợi?}
    I[Kiểm tra JSON/logfmt/regexp,<br/>schema và __error__]
    J[Kiểm tra parsed field filter,<br/>type và giá trị]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F -->|Không| G
    F -->|Có| H
    H -->|Không| I
    H -->|Có| J
```

Thử theo từng bước giúp xác định lớp lọc nào loại hết entries. Không sửa cả selector, parser và filter cùng lúc vì sẽ khó biết nguyên nhân.

## 21. Bài thực hành: tìm lỗi checkout bằng ba lớp lọc

**Bối cảnh giả định:** ứng dụng checkout ở prod ghi JSON logs vào Loki. Stream labels có `service_name`, `environment`, `cluster`. Log line có `level`, `status_code`, `duration`, `message`, đôi khi `trace_id`. Dữ liệu dưới đây là ví dụ học tập, không phải log production.

### Bộ dữ liệu mẫu

```json
{"level":"info","status_code":200,"duration":"32ms","message":"request completed"}
{"level":"error","status_code":503,"duration":"1.25s","message":"payment upstream timeout","trace_id":"4a7d1c9be60f4ab2bf627e931eab17d0"}
{"level":"info","status_code":200,"duration":"45ms","message":"the word error appears in help text"}
{"level":"error","status_code":402,"duration":"120ms","message":"payment declined"}
{"level":"error","status_code":504,"duration":"2.4s","message":"gateway deadline exceeded"}
```

Tất cả dòng thuộc stream giả định:

```text
{service_name="checkout", environment="prod", cluster="cluster-a"}
```

### Phần A — Chỉ dùng stream selector

1. Mở Explore, chọn Loki datasource và khoảng thời gian chứa bộ dữ liệu.
2. Chạy `{service_name="checkout", environment="prod"}`.
3. Thử thêm `cluster="cluster-a"`.
4. Đổi `environment="staging"` và giải thích vì sao query không có kết quả.
5. Thử `service_name=~"checkout|payment"` và so số streams với exact selector.

### Phần B — Lọc raw line content

6. Thêm `|= "timeout"`; ghi những dòng được trả.
7. Thử `|= "error"`; giải thích vì sao dòng level=info có chữ error trong message vẫn có thể xuất hiện.
8. Thử `|~ "(?i)timeout|deadline exceeded"`.
9. Thử `!= "health check"` và giải thích đây là lọc raw line, không phải label matcher.
10. So sánh query chỉ có selector với query có line filter để hiểu tập entries giảm ra sao.

### Phần C — Parse JSON và lọc field

11. Thêm `| json`; xem field được trích.
12. Dùng `| level="error"`; so kết quả với `|= "error"`.
13. Dùng `| status_code >= 500`; xác định dòng 503 và 504.
14. Dùng `| duration > 1s` nếu parser/field type hỗ trợ; kiểm tra 1.25s và 2.4s.
15. Kết hợp selector + raw filter `|= "payment"` + parser + field filters.
16. Thử query `{level="error"}`; giải thích vì sao nó không thay cho parser nếu level không phải stream label.

### Phần D — Hiểu schema, metadata và hiệu năng

17. Thêm một dòng không phải JSON vào stream, chạy `| json` và quan sát parse error.
18. Kiểm tra `__error__` theo khả năng phiên bản; phân biệt parser error với No data.
19. Xác định `trace_id` là JSON field, structured metadata hay stream label trong môi trường thực hành; không giả định.
20. So sánh selector hẹp với `{service_name=~".+"}` trên time range rộng; xem query stats/cost theo khả năng hệ thống.
21. Đổi variable `service` giữa checkout/payment; kiểm tra query sau interpolation.
22. Thử Include All và Multi-value, xác nhận không truyền literal `All` hoặc sai regex.

### Phần E — Liên kết điều tra đa tín hiệu

23. Từ log có `trace_id`, mở Tempo Trace view qua link đã cấu hình nếu trace tồn tại và tài khoản có quyền.
24. Mở Prometheus Explore với cùng service/environment/time range; đối chiếu HTTP 5xx ratio và throughput.
25. Ghi rõ **số log lines timeout** khác **số HTTP requests lỗi**; không cộng hoặc so trực tiếp nếu population khác.
26. Viết một ghi chú ngắn gồm selector, line filter, parser, field filters, time range, kết quả và giới hạn dữ liệu.

### Tiêu chí đạt

| Năng lực | Bằng chứng cần trình bày |
|---|---|
| Stream selector | Chọn đúng service/environment/cluster từ labels thật |
| Line filter | Tìm literal/regex đúng raw content |
| Parsed fields | Parse JSON rồi lọc level/status/duration |
| Phân biệt lớp | Giải thích vì sao parsed field không tự là stream label |
| Pipeline order | Thu hẹp selector và lọc phù hợp trước parser |
| Cardinality | Tránh trace_id/request_id làm stream label không cần thiết |
| Grafana Explore | Dùng Label browser, Logs view, Inspect/Query inspector |
| Schema/error | Nhận biết field thiếu, parse error, No data |
| Multi-signal | Liên kết log với Prometheus/Tempo bằng context thật |
| Security | Không lộ PII/secret; backend vẫn enforce quyền |

## 22. Câu hỏi tự kiểm tra

1. Stream selector `{service_name="checkout"}` lọc dữ liệu nào?
2. Nếu `level` chỉ nằm trong JSON line, vì sao `{level="error"}` không đúng mục đích?
3. Khác biệt giữa `|= "error"` và `| json | level="error"` là gì?
4. Toán tử `!=` trong `{environment!="dev"}` khác `!= "health"` sau selector thế nào?
5. Khi nào dùng `|~` thay `|=`?
6. Vì sao selector `service_name=~".+"` có thể tốn kém dù có matcher?
7. Tại sao không nên dùng `trace_id` hoặc `request_id` làm stream label?
8. Sau `| json`, field `status_code` có tự trở thành indexed stream label không?
9. Nếu muốn lọc HTTP status từ 500 trở lên, vì sao parsed numeric filter thường rõ nghĩa hơn line filter `|= "500"`?
10. Vì sao nên đặt selector và line filter trước parser khi điều đó không làm mất kết quả?
11. Khi nào raw line filter trước parser có thể bỏ sót log?
12. Label browser có hiển thị mọi JSON key không?
13. Structured metadata khác stream labels ở điểm nào?
14. Vì sao `level="error"` có thể là parsed field ở một Loki và stream label ở một hệ thống khác?
15. No data có nhất thiết nghĩa là không có lỗi trong ứng dụng không?
16. Nếu `duration` là `1250` milliseconds, filter `duration > 1s` có hợp lệ không nếu field chỉ là numeric milliseconds?
17. LogQL `count_over_time` đếm log lines hay HTTP requests?
18. Vì sao transformations trong Grafana không nhất thiết giảm lượng dữ liệu Loki đã phải quét?
19. Nếu một dòng JSON parse lỗi, có nên lọc bỏ `__error__` ngay lập tức không?
20. Vì sao phải kiểm tra field names sau transformations trước khi tạo Data link?

**Gợi ý:** (1) stream có label service_name; (2) selector không parse JSON; (3) raw substring vs field value; (4) label vs raw line; (5) khi cần regex; (6) chọn quá nhiều streams; (7) cardinality cao; (8) không; (9) tránh khớp nhầm text ở field khác/format khác; (10) giảm số entries parser xử lý; (11) format/escaping/field order khác; (12) không; (13) metadata entry không phải indexed stream label; (14) ingestion schema khác; (15) không; (16) không, phải so 1250 hoặc đổi sang seconds; (17) log lines; (18) transform sau query; (19) không nếu đang điều tra lỗi parse; (20) output field name có thể đổi.

## 23. Ghi nhớ

**Phân biệt lọc nhãn nguồn với lọc nội dung hoặc trường log** là điều kiện để viết LogQL đúng và kiểm soát chi phí truy vấn. **Stream selector** trong `{...}` chọn streams theo các labels được index như service, environment, cluster. **Line filters** `|=`, `!=`, `|~`, `!~` xét raw log line theo literal hoặc regex. **Parsed-field filters** chỉ có ý nghĩa sau parser như `| json`, `| logfmt`, `| regexp` hoặc `| pattern`; field được trích không tự trở thành stream label. Hãy chọn selector đủ hẹp, lọc nội dung khi đúng nghĩa, parse khi cần field semantics, rồi kiểm tra tên/kiểu field và parse errors trong Explore. Giữ label cardinality thấp, không đưa trace/request/user ID thành stream labels chỉ để tiện tìm; dùng structured metadata hoặc field theo schema hỗ trợ. Cuối cùng, phân biệt log lines với requests/metrics/traces, giữ đúng time range và quyền truy cập. Một query tốt không chỉ trả kết quả: **nó phải chọn đúng streams, lọc đúng ý nghĩa và để người trực kiểm chứng được từng bước**.
