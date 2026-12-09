# Khóa, kiểu giá trị, phạm vi và ý nghĩa của cấu hình

Một tệp cấu hình thường trông giống tập hợp các cặp khóa-giá trị. Nhưng để một hệ thống hiểu đúng cấu hình, chỉ có tên khóa và giá trị là chưa đủ. Ta còn phải biết khóa thuộc namespace nào, giá trị có kiểu gì, cấu hình áp dụng trong phạm vi nào, giá trị mặc định được chọn ra sao và mỗi lựa chọn làm thay đổi hành vi hệ thống như thế nào.

Trong lập trình khai báo, cấu hình là một dạng đặc tả: người vận hành mô tả trạng thái hoặc chính sách mong muốn, còn chương trình đọc, kiểm tra và diễn giải đặc tả đó. Một khóa như `server.port` có thể điều khiển cổng lắng nghe; `database.pool.max-size` giới hạn tài nguyên; `logging.level` xác định mức ghi log. Nếu khóa sai tên, giá trị sai kiểu hoặc phạm vi bị hiểu nhầm, hệ thống có thể khởi động thất bại, hoạt động ngoài dự kiến hoặc tạo ra tác dụng phụ khó phát hiện.

Bài học này tập trung vào bốn khía cạnh phải được thiết kế cùng nhau: **khóa cấu hình**, **kiểu giá trị**, **phạm vi áp dụng** và **ngữ nghĩa của cấu hình**. Các ví dụ dùng YAML và Java để minh họa, nhưng nguyên tắc cũng áp dụng cho JSON, TOML, biến môi trường, command line, DSL và hệ thống desired state.

## 1. Cấu hình là một hợp đồng dữ liệu

Giả sử một dịch vụ web cần các thông tin:

```yaml
server:
  host: 0.0.0.0
  port: 8080
  request-timeout: 5s

database:
  url: jdbc:postgresql://db.internal:5432/app
  pool:
    min-size: 2
    max-size: 12

logging:
  level: INFO
```

Đoạn cấu hình mô tả một số lựa chọn mà chương trình cần để vận hành. Nó tạo ra một hợp đồng giữa người cung cấp cấu hình và thành phần đọc cấu hình:

- Người cung cấp phải dùng đúng tên khóa và cung cấp giá trị thuộc kiểu được chấp nhận.
- Thành phần đọc phải biết khóa nào được hỗ trợ, khóa nào bắt buộc và giá trị mặc định nào được áp dụng.
- Hệ thống phải xác định phạm vi mà cấu hình có hiệu lực và thời điểm cấu hình được đọc hoặc cập nhật.
- Mỗi khóa phải có ý nghĩa đủ rõ để người vận hành dự đoán được tác động.

Vì vậy, cấu hình nên được xem như một API dữ liệu có schema và phiên bản. Thay đổi tên khóa, kiểu giá trị, mặc định hoặc cách diễn giải có thể phá vỡ tương thích giống như thay đổi một API phần mềm.

## 2. Khóa cấu hình: định danh và tổ chức namespace

Khóa (*key*) định danh một lựa chọn cấu hình. Một khóa tốt cần ổn định, dễ đọc, không nhập nhằng và thể hiện được chủ thể mà nó điều khiển.

### 2.1. Khóa đơn và khóa phân cấp

Khóa đơn giản:

```yaml
port: 8080
timeout: 5
```

Hai khóa này quá chung nếu cùng một ứng dụng có nhiều loại cổng và thời gian chờ. Khóa phân cấp cung cấp ngữ cảnh:

```yaml
server:
  port: 8080
  request-timeout: 5s

database:
  connection-timeout: 2s
```

Trong một hệ thống có thể biểu diễn đường dẫn khóa dưới dạng `server.port`, `server.request-timeout` và `database.connection-timeout`. Namespace giúp tránh va chạm tên và làm rõ thành phần sở hữu khóa.

### 2.2. Quy ước đặt tên

Một bộ quy ước nên xác định:

- Dùng chữ thường hay phân biệt chữ hoa/thường.
- Dùng dấu chấm, dấu gạch ngang hay dấu gạch dưới để phân cấp hoặc phân tách từ.
- Tên khóa dùng danh từ, động từ hay cụm mô tả thuộc tính.
- Đơn vị có nằm trong tên khóa hay trong định dạng giá trị.
- Tên cũ được giữ tương thích trong bao lâu khi đổi tên.

Ví dụ, chọn `request-timeout` và quy định giá trị có hậu tố đơn vị như `5s` sẽ rõ hơn khóa `timeout: 5`, vì người đọc không phải đoán 5 là mili giây, giây hay phút.

Không nên tạo nhiều khóa gần nghĩa như `timeout`, `request-timeout`, `read-timeout` mà không giải thích quan hệ của chúng. Nếu có nhiều lớp timeout, hãy định nghĩa từng lớp áp dụng ở đâu và thứ tự ưu tiên của chúng.

### 2.3. Khóa lạ và lỗi chính tả

Một lỗi như `server.prt` có thể bị bỏ qua âm thầm nếu chương trình cho phép khóa không biết. Điều này nguy hiểm vì người vận hành tưởng đã cấu hình cổng mới trong khi ứng dụng vẫn dùng mặc định.

Với cấu hình do ứng dụng kiểm soát, nên cân nhắc chế độ từ chối khóa không được nhận diện hoặc ít nhất phát cảnh báo rõ ràng. Một số hệ thống mở rộng có chủ đích bằng plugin hoặc namespace tùy biến; khi đó cần quy định vùng khóa nào được mở rộng và thành phần nào chịu trách nhiệm xác thực.

## 3. Kiểu giá trị: đừng để mọi thứ trở thành chuỗi

Kiểu giá trị xác định cách parser đọc dữ liệu, cách chương trình kiểm tra và cách sử dụng giá trị. Một schema cấu hình thường có các kiểu sau:

| Kiểu | Ví dụ | Ý nghĩa cần xác định |
|---|---|---|
| String | `host: "api.internal"` | Chuỗi ký tự, quy tắc mã hóa và chuẩn hóa |
| Integer | `port: 8080` | Miền số nguyên hợp lệ và giới hạn |
| Decimal | `ratio: 0.75` | Độ chính xác, quy tắc làm tròn |
| Boolean | `enabled: true` | Chỉ nhận true/false hay có thêm alias |
| Duration | `timeout: 5s` | Đơn vị, độ chính xác và giá trị không hợp lệ |
| Timestamp | `expires-at: "2026-12-31T23:59:59Z"` | Múi giờ và định dạng thời gian |
| Enum | `level: INFO` | Tập giá trị được phép và cách xử lý chữ hoa/thường |
| List | `allowed-origins: ["a", "b"]` | Thứ tự, phần tử trùng và cách merge |
| Map/Object | `pool: {min-size: 2, max-size: 12}` | Schema con và trường bắt buộc |

### 3.1. Chuỗi và số

Không nên đặt số dưới dạng chuỗi nếu chương trình cần thực hiện phép tính hoặc so sánh số:

```yaml
port: 8080       # số nguyên
max-retries: 3   # số nguyên
service-name: "8080" # chuỗi, khác kiểu với port
```

Một số parser có thể chuyển chuỗi thành số trong một số ngữ cảnh, nhưng không nên phụ thuộc vào chuyển đổi ngầm. Schema cần quy định kiểu rõ và báo lỗi khi giá trị không phù hợp.

### 3.2. Boolean và các giá trị dễ nhập nhằng

Nên dùng giá trị boolean rõ ràng:

```yaml
feature-enabled: true
maintenance-mode: false
```

Các từ như `yes`, `no`, `on`, `off` có thể được diễn giải khác nhau giữa phiên bản YAML hoặc parser. Dùng `true` và `false` giúp cấu hình dễ chuyển đổi và ít phụ thuộc dialect hơn.

### 3.3. Duration và đơn vị

Một số nguyên `5000` không cho biết đó là mili giây hay giây. Có thể chọn một đơn vị cố định trong schema, hoặc dùng định dạng có hậu tố:

```yaml
connect-timeout: 5000ms
request-timeout: 5s
cache-ttl: 15m
```

Schema cần quy định những đơn vị được hỗ trợ, cách làm tròn và giới hạn. Ví dụ `0s` có nghĩa là tắt timeout, timeout tức thì hay dùng giá trị mặc định? Không có một quy ước chung; ý nghĩa phải được định nghĩa theo từng khóa.

### 3.4. Enum thay cho chuỗi tự do

Nếu chỉ có một số lựa chọn hợp lệ, nên dùng enum:

```yaml
logging:
  level: INFO
```

Tập giá trị có thể là `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR`. Giá trị `VERBOSE` không thuộc tập cho phép thì cần được báo lỗi hoặc xử lý theo chính sách tương thích đã công bố.

## 4. Phân biệt thiếu khóa, null, rỗng và giá trị mặc định

Bốn trạng thái này thường bị gộp nhầm, nhưng có thể mang ý nghĩa khác nhau:

| Trạng thái | Ví dụ YAML | Câu hỏi ngữ nghĩa |
|---|---|---|
| Thiếu khóa | Không có `proxy` | Có dùng mặc định không? |
| Null | `proxy: null` | Có nghĩa là xóa, không cấu hình hay không hợp lệ? |
| Giá trị rỗng | `proxy: ""` hoặc `allowed: []` | Có nghĩa là chuỗi rỗng/danh sách rỗng hay quay về mặc định? |
| Giá trị mặc định tường minh | `retries: 3` | Có phải người vận hành chủ động chọn 3? |

Ví dụ, với `allowed-origins`:

- Thiếu khóa có thể dùng danh sách mặc định.
- `allowed-origins: []` có thể có nghĩa là không cho phép origin nào.
- `allowed-origins: null` có thể bị từ chối hoặc được định nghĩa là không cấu hình.

Nếu chương trình coi cả ba trường hợp là giống nhau, người vận hành không thể diễn đạt được chính sách cần thiết. Schema và tài liệu phải nói rõ hành vi.

Một quy tắc hữu ích là không dùng `null` làm tín hiệu xóa hoặc kế thừa nếu không có hợp đồng rõ ràng. Với cấu hình phân cấp, có thể cần một giá trị đặc biệt như `inherit`, `unset` hoặc thao tác xóa riêng, thay vì dựa vào cách parser tình cờ xử lý `null`.

## 5. Phạm vi cấu hình: áp dụng cho ai và ở đâu?

Phạm vi (*scope*) cho biết một giá trị có hiệu lực trên phần nào của hệ thống. Một khóa có thể được áp dụng ở nhiều cấp:

- **Toàn hệ thống:** ảnh hưởng đến toàn bộ tiến trình hoặc cụm dịch vụ.
- **Môi trường:** cấu hình riêng cho `development`, `staging` hoặc `production`.
- **Tenant/tổ chức:** mỗi khách hàng hoặc tổ chức có lựa chọn riêng.
- **Tài nguyên:** cấu hình cho một service, job, worker, topic hoặc đối tượng cụ thể.
- **Request/session:** lựa chọn tạm thời cho một yêu cầu hoặc phiên làm việc, nếu kiến trúc cho phép.

Ví dụ:

```yaml
global:
  logging:
    level: INFO

environments:
  production:
    logging:
      level: WARN

tenants:
  tenant-a:
    report-format: csv
```

Trong ví dụ, mức log mặc định áp dụng toàn hệ thống, production ghi đè mức log, còn tenant A có định dạng báo cáo riêng. Đây là một mô hình minh họa; mỗi ứng dụng cần định nghĩa rõ cấu trúc và thuật toán chọn cấu hình hiệu lực.

### 5.1. Phạm vi hẹp hơn có ghi đè phạm vi rộng hơn không?

Một quy tắc thường gặp là cấu hình cụ thể hơn ghi đè cấu hình tổng quát hơn:

\[
\text{global} \rightarrow \text{environment} \rightarrow \text{tenant} \rightarrow \text{resource}
\]

Tuy nhiên, đây không phải quy tắc tự động của mọi định dạng. Hệ thống phải định nghĩa thứ tự ưu tiên và cách kết hợp. Ví dụ, cấu hình resource có thể ghi đè `timeout` của tenant, nhưng không được phép ghi đè chính sách bảo mật toàn cục.

Một số thuộc tính có thể không được ghi đè ở phạm vi thấp hơn, chẳng hạn giới hạn tối đa kết nối hoặc yêu cầu mã hóa. Vì vậy, phạm vi và quyền ghi đè là hai thuộc tính riêng của khóa.

### 5.2. Phạm vi dữ liệu khác với phạm vi quyền cấu hình

Tenant A có thể sở hữu cấu hình riêng cho định dạng báo cáo, nhưng không nhất thiết được thay đổi cấu hình kết nối cơ sở dữ liệu hoặc chính sách xác thực. Cần xác định:

- Ai được đọc khóa?
- Ai được sửa khóa?
- Phạm vi nào được phép ghi đè?
- Giá trị nào là bí mật hoặc nhạy cảm?
- Thay đổi có cần phê duyệt hoặc audit không?

Không nên xem việc đặt cấu hình dưới namespace `tenant-a` là đủ để bảo đảm quyền truy cập. Quyền phải được kiểm tra ở tầng lưu trữ và API cập nhật cấu hình.

## 6. Thứ tự ưu tiên giữa nhiều nguồn cấu hình

Một ứng dụng có thể nhận cấu hình từ nhiều nguồn:

1. Giá trị mặc định trong chương trình.
2. Tệp cấu hình mặc định.
3. Tệp theo môi trường.
4. Biến môi trường.
5. Tham số dòng lệnh.
6. Nguồn cấu hình từ xa hoặc kho cấu hình tập trung.

Ví dụ, `server.port` có thể là 8080 trong tệp mặc định, 8081 trong tệp staging và 9000 trong biến môi trường của một container. Giá trị hiệu lực phụ thuộc thứ tự ưu tiên do ứng dụng quy định.

Một quy tắc đơn giản có thể là “nguồn có độ ưu tiên cao hơn ghi đè nguồn thấp hơn”:

\[
V_{effective}(k) = \operatorname{highestPriorityValue}(k)
\]

Nhưng cần định nghĩa thêm:

- Nguồn nào được đọc trước và nguồn nào có ưu tiên cao hơn?
- Giá trị thiếu có giữ giá trị trước đó hay xóa nó?
- `null` có ghi đè giá trị cũ không?
- Map được merge đệ quy hay thay thế toàn bộ?
- List được thay thế, nối thêm hay hợp nhất theo khóa?
- Hai nguồn cùng ưu tiên nhưng xung đột thì xử lý thế nào?

### 6.1. Ví dụ merge map và list

Nguồn mặc định:

```yaml
server:
  port: 8080
  compression: true

features:
  - search
  - export
```

Nguồn production:

```yaml
server:
  port: 8443

features:
  - search
  - audit
```

Nếu merge map theo khóa con, kết quả có thể là `server.port = 8443` và `server.compression = true`. Nhưng list `features` có thể được thay thế hoàn toàn thành `[search, audit]`, hoặc nối thành `[search, export, search, audit]` nếu hệ thống chọn append. Hai kết quả khác nhau đáng kể.

Vì vậy, không có một chiến lược merge duy nhất đúng cho mọi kiểu. Nên quy định rõ theo kiểu dữ liệu hoặc theo từng khóa. Với chính sách bảo mật, append và replace có thể tạo khác biệt lớn về quyền được cấp; không nên dựa vào hành vi merge ngầm.

## 7. Ý nghĩa của cấu hình: mỗi khóa phải mô tả tác động

Kiểu dữ liệu cho biết một giá trị được biểu diễn ra sao; ngữ nghĩa cho biết chương trình làm gì với giá trị đó.

Ví dụ:

```yaml
cache:
  enabled: true
  ttl: 10m
  max-entries: 5000
```

Schema có thể xác nhận `enabled` là Boolean, `ttl` là Duration và `max-entries` là số nguyên dương. Nhưng người vận hành vẫn cần biết:

- `enabled: false` có tắt cache hoàn toàn hay chỉ ngừng ghi cache mới?
- `ttl` được tính từ lúc ghi hay từ lần truy cập cuối?
- `max-entries` là giới hạn cứng hay mục tiêu gần đúng?
- Khi vượt giới hạn, hệ thống từ chối ghi, xóa mục cũ hay dùng chiến lược eviction nào?
- Thay đổi `ttl` có ảnh hưởng các mục đã lưu hay chỉ các mục mới?

Một tài liệu cấu hình đầy đủ nên mô tả đơn vị, miền hợp lệ, mặc định, phạm vi, ưu tiên, thời điểm có hiệu lực, tác dụng phụ và hành vi khi giá trị không hợp lệ.

### 7.1. Giá trị là giới hạn cứng hay gợi ý?

Các khóa như `max-connections`, `max-memory` hoặc `replicas` có thể mang ngữ nghĩa khác nhau:

- **Hard limit:** hệ thống tuyệt đối không được vượt quá giá trị.
- **Target/desired value:** controller cố gắng đạt giá trị, nhưng trạng thái thực tế có thể tạm thời khác.
- **Hint:** engine có thể xem xét như gợi ý tối ưu, không phải bảo đảm.

Không nên dùng tên khóa giống nhau cho các ý nghĩa này mà không ghi rõ. Một cấu hình desired state như `replicas: 3` thường là mục tiêu mà controller liên tục đối soát; nó không bảo đảm ngay lập tức có đúng ba bản sao đang sẵn sàng.

### 7.2. Giá trị tĩnh và biểu thức được đánh giá

Một số hệ thống cho phép cấu hình chứa tham chiếu hoặc biểu thức:

```yaml
database:
  password: ${DB_PASSWORD}
server:
  port: ${SERVER_PORT:8080}
```

Đây không còn là giá trị tĩnh đơn thuần. Resolver phải xác định cú pháp tham chiếu, nguồn tra cứu, mặc định khi thiếu và cách báo lỗi. Không nên đánh giá biểu thức tùy ý hoặc thực thi mã từ tệp cấu hình nếu không có sandbox và mô hình bảo mật phù hợp.

## 8. Schema và validation

Schema mô tả cấu trúc hợp lệ của cấu hình. Nó có thể quy định:

- Khóa bắt buộc và khóa tùy chọn.
- Kiểu dữ liệu của từng khóa.
- Giá trị mặc định.
- Miền giá trị, giới hạn min/max hoặc pattern.
- Enum được chấp nhận.
- Quan hệ giữa các khóa.
- Khóa bị deprecated hoặc không còn hỗ trợ.
- Quy tắc phạm vi và quyền ghi đè.

Ví dụ JSON Schema rút gọn:

```json
{
  "type": "object",
  "properties": {
    "server": {
      "type": "object",
      "properties": {
        "port": {
          "type": "integer",
          "minimum": 1,
          "maximum": 65535
        },
        "request-timeout-seconds": {
          "type": "number",
          "exclusiveMinimum": 0
        }
      },
      "required": ["port"],
      "additionalProperties": false
    }
  },
  "required": ["server"]
}
```

Schema này kiểm tra kiểu và giới hạn cấu trúc. Trong hệ thống thực tế, có thể cần thêm validation liên trường, chẳng hạn `pool.min-size <= pool.max-size`, hoặc nếu `tls.enabled` là true thì chứng thư và khóa riêng phải được cung cấp.

### 8.1. Validation theo nhiều tầng

Có thể chia kiểm tra thành:

1. **Syntax validation:** tệp YAML/JSON có cú pháp hợp lệ không?
2. **Shape validation:** các object, list và khóa có đúng cấu trúc không?
3. **Type validation:** giá trị có đúng kiểu không?
4. **Range validation:** số, thời gian hoặc chuỗi có nằm trong miền cho phép không?
5. **Cross-field validation:** các khóa liên quan có nhất quán không?
6. **Context validation:** giá trị có hợp lệ trong môi trường, tenant hoặc tài nguyên hiện tại không?
7. **Operational validation:** tài nguyên, endpoint hoặc chứng thư tham chiếu có thực sự sẵn sàng không?

Không phải mọi kiểm tra đều nên thực hiện lúc parse. Ví dụ, kiểm tra cú pháp và kiểu có thể làm ngay khi nạp cấu hình; kiểm tra kết nối cơ sở dữ liệu có thể thực hiện ở giai đoạn khởi động hoặc health check tùy yêu cầu sẵn sàng của hệ thống.

### 8.2. Từ chối hay bỏ qua khóa không biết?

Với ứng dụng có schema đóng, từ chối khóa không biết giúp phát hiện lỗi chính tả và cấu hình cũ. Với hệ thống plugin, có thể cho phép namespace mở rộng nhưng phải phân định rõ namespace nào do plugin nào sở hữu.

Nếu chỉ cảnh báo, thông báo cần nêu đường dẫn khóa và nguồn cấu hình. Tránh log toàn bộ giá trị vì có thể làm lộ mật khẩu hoặc token.

## 9. Từ cấu hình thô đến cấu hình hiệu lực

Một hệ thống thường không sử dụng trực tiếp cây YAML vừa đọc. Thay vào đó, nó có thể thực hiện một pipeline:

```mermaid
flowchart TD
    A[Đọc các nguồn cấu hình] --> B[Parse thành cấu trúc có kiểu]
    B --> C[Chuẩn hóa tên và đơn vị]
    C --> D[Merge theo thứ tự ưu tiên]
    D --> E[Áp dụng mặc định]
    E --> F[Validate schema và quan hệ khóa]
    F --> G[Resolve tham chiếu và bí mật]
    G --> H[Tạo effective configuration]
    H --> I[Khởi tạo hoặc cập nhật thành phần]
```

Thứ tự chính xác có thể khác. Ví dụ, một hệ thống cần áp dụng mặc định trước khi merge; hệ thống khác chỉ áp dụng mặc định cho khóa chưa có giá trị sau khi merge. Điều quan trọng là pipeline phải có quy tắc ổn định và có thể kiểm thử.

**Effective configuration** là cấu hình cuối cùng mà một thành phần thực sự sử dụng sau khi đã giải quyết nguồn, mặc định, kiểu, phạm vi và ghi đè. Khi chẩn đoán lỗi, nên có cách xem giá trị hiệu lực cùng nguồn gốc của nó mà không tiết lộ bí mật.

### 9.1. Theo dõi nguồn gốc giá trị

Giả sử `server.port` có giá trị 8080 trong mặc định, 8443 trong tệp production và 9443 trong biến môi trường. Công cụ chẩn đoán nên cho biết:

```text
server.port = 9443
source = environment variable SERVER_PORT
overrode = application-production.yml
```

Thông tin nguồn gốc giúp giải thích vì sao giá trị hiệu lực khác tệp cấu hình mà người vận hành đang xem. Với khóa bí mật, chỉ hiển thị tên nguồn hoặc trạng thái đã được nạp, không hiển thị nội dung bí mật.

## 10. Cấu hình tĩnh, cấu hình động và thời điểm có hiệu lực

Không phải mọi khóa đều có thể thay đổi trong lúc ứng dụng đang chạy.

- **Startup-only:** chỉ được đọc khi khởi động, ví dụ cổng lắng nghe hoặc cấu trúc pool được tạo lúc startup.
- **Reloadable:** có thể nạp lại khi tệp hoặc nguồn cấu hình thay đổi.
- **Per-request:** được chọn cho từng request từ context hoặc policy đã xác thực.
- **Controller-managed:** được controller quan sát và đối soát liên tục với trạng thái mong muốn.

Tài liệu khóa nên ghi rõ thời điểm có hiệu lực. Nếu thay đổi `server.port` nhưng ứng dụng không hỗ trợ reload, người vận hành cần restart. Nếu thay đổi `logging.level` được hỗ trợ hot reload, hệ thống có thể áp dụng ngay.

### 10.1. Cập nhật nguyên tử

Khi nạp lại cấu hình, tránh để các thread nhìn thấy trạng thái nửa cũ nửa mới. Một cách thiết kế là parse, merge và validate toàn bộ cấu hình mới trong một đối tượng bất biến; chỉ khi hợp lệ mới thay thế tham chiếu cấu hình hiệu lực bằng một thao tác nguyên tử.

Nếu validation thất bại, hệ thống có thể tiếp tục dùng cấu hình cũ và báo lỗi rõ ràng. Chính sách này phù hợp với nhiều ứng dụng nhưng không phải mọi thay đổi đều an toàn khi rollback; một số thao tác đã tạo tác dụng phụ bên ngoài không thể tự hoàn tác.

### 10.2. Thay đổi cấu hình có thể tạo tác dụng phụ

Một giá trị cấu hình có thể làm hệ thống:

- Mở hoặc đóng listener mạng.
- Tạo hoặc đóng connection pool.
- Thay đổi quyền truy cập.
- Xóa cache hoặc thay đổi chiến lược eviction.
- Tạo thêm hoặc thu hẹp tài nguyên.
- Gửi yêu cầu tới dịch vụ bên ngoài.

Vì vậy, cập nhật cấu hình không chỉ là thay một giá trị trong bộ nhớ. Cần phân loại khóa nào chỉ ảnh hưởng cách tính toán, khóa nào thay đổi tài nguyên hoặc trạng thái bên ngoài, và có cần bước prepare/commit/rollback hay không.

## 11. Biểu diễn cấu hình trong Java bằng kiểu dữ liệu

Một cách giảm lỗi là chuyển cấu hình thô thành đối tượng có kiểu và bất biến sau khi validation:

```java
record PoolConfig(int minSize, int maxSize) {
    PoolConfig {
        if (minSize < 0) {
            throw new IllegalArgumentException("minSize must be >= 0");
        }
        if (maxSize < 1 || minSize > maxSize) {
            throw new IllegalArgumentException("invalid pool size range");
        }
    }
}

record ServerConfig(String host, int port, Duration requestTimeout) {
    ServerConfig {
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("port out of range");
        }
        if (requestTimeout.isNegative() || requestTimeout.isZero()) {
            throw new IllegalArgumentException("requestTimeout must be positive");
        }
    }
}
```

Ở đây, constructor xác nhận bất biến của đối tượng. Khi `ServerConfig` đã được tạo thành công, thành phần sử dụng có thể dựa vào những điều kiện đó thay vì kiểm tra lại ở mọi nơi.

Một cấu hình lớn có thể được chia thành các record theo namespace như `DatabaseConfig`, `LoggingConfig`, `CacheConfig`. Cách chia này phản ánh quyền sở hữu và phạm vi tác động của từng thành phần.

## 12. Phiên bản, đổi tên và tương thích cấu hình

Schema cấu hình thay đổi theo thời gian. Một khóa có thể được thêm, đổi tên, đổi kiểu hoặc bỏ đi. Nếu không có chính sách tương thích, bản phát hành mới có thể làm ứng dụng cũ không khởi động hoặc âm thầm đổi hành vi.

Một vòng đời thay đổi an toàn thường gồm:

1. Thêm khóa mới với mặc định tương thích.
2. Nếu thay tên, hỗ trợ khóa cũ trong một giai đoạn chuyển tiếp.
3. Nếu cả khóa cũ và mới cùng xuất hiện, quy định rõ khóa nào ưu tiên hoặc từ chối xung đột.
4. Phát cảnh báo có đường dẫn khóa và hướng dẫn migration.
5. Cập nhật ví dụ và schema.
6. Chỉ loại bỏ khóa cũ sau thời gian deprecation đã công bố.

### 12.1. Đổi kiểu giá trị

Đổi `timeout` từ số nguyên mili giây sang chuỗi duration như `5s` là thay đổi có thể phá vỡ tương thích. Một số nguyên `5` trước đây có thể mang nghĩa 5 mili giây; nếu bản mới hiểu là 5 giây, hành vi thay đổi gấp nghìn lần.

Giải pháp có thể là tạo khóa mới `request-timeout`, giữ khóa cũ trong giai đoạn chuyển tiếp và yêu cầu người dùng chuyển đổi rõ ràng. Không nên âm thầm đoán đơn vị dựa trên độ lớn giá trị.

### 12.2. Mặc định cũng là một phần của API

Ngay cả khi không đổi tên hay kiểu, thay mặc định `max-connections` từ 10 lên 100 cũng có thể tăng tải cơ sở dữ liệu đáng kể. Thay mặc định `feature-enabled` từ false sang true có thể bật hành vi mới cho mọi triển khai.

Vì vậy, mọi thay đổi default cần được review như thay đổi hành vi, có ghi chú phát hành và kiểm thử tải hoặc tương thích khi phù hợp.

## 13. Bảo mật và bí mật trong cấu hình

Không phải mọi giá trị cấu hình đều có thể lưu hoặc hiển thị như văn bản thông thường. Mật khẩu, API key, token, private key và chuỗi kết nối có thông tin xác thực cần được bảo vệ.

Một số nguyên tắc:

- Tách bí mật khỏi tệp cấu hình thông thường; tham chiếu đến secret manager hoặc cơ chế cấp phát bí mật được kiểm soát.
- Không commit bí mật thật vào kho mã nguồn.
- Giới hạn quyền đọc và sửa theo nguyên tắc tối thiểu.
- Không ghi giá trị bí mật vào log, exception, metric label hoặc trang chẩn đoán.
- Có quy trình xoay vòng, thu hồi và kiểm tra hạn sử dụng.
- Khi in effective configuration, đánh dấu khóa nhạy cảm và che giá trị.
- Xác thực quyền ở cả nguồn cung cấp và thành phần tiêu thụ cấu hình.

Ví dụ tham chiếu:

```yaml
database:
  username: app_user
  password: ${SECRET_STORE:database/app/password}
```

Cú pháp trên chỉ minh họa ý tưởng tham chiếu; resolver thực tế phải xác định nguồn bí mật, quyền truy cập, hành vi khi secret không tồn tại và cách reload khi secret được xoay vòng.

## 14. Kiểm thử cấu hình

Một cấu hình hợp lệ về cú pháp chưa chắc hợp lệ về nghiệp vụ. Nên kiểm thử theo các lớp:

| Loại kiểm thử | Ví dụ | Mục tiêu |
|---|---|---|
| Parse | YAML thiếu dấu `:` | Phát hiện lỗi cú pháp |
| Type | `port: "eight thousand"` | Phát hiện sai kiểu |
| Range | `port: 70000` | Phát hiện ngoài miền |
| Required | Thiếu `database.url` | Phát hiện khóa bắt buộc chưa có |
| Cross-field | `min-size > max-size` | Kiểm tra quan hệ giữa khóa |
| Scope | Tenant B không được nhận cấu hình tenant A | Ngăn rò rỉ phạm vi |
| Precedence | Env var ghi đè tệp theo quy tắc | Xác minh giá trị hiệu lực |
| Merge | List được replace hay append đúng đặc tả | Tránh hợp nhất ngoài ý muốn |
| Compatibility | Tệp cấu hình phiên bản cũ | Kiểm tra migration và cảnh báo |
| Reload | Cấu hình mới không hợp lệ | Không áp dụng trạng thái nửa vời |
| Secret handling | In diagnostic/log | Không để lộ bí mật |

### 14.1. Kiểm thử theo bảng trường hợp

Với mỗi khóa quan trọng, nên có các trường hợp:

- Không khai báo khóa.
- Khai báo giá trị mặc định tường minh.
- Giá trị biên nhỏ nhất và lớn nhất.
- Giá trị sai kiểu hoặc sai enum.
- `null`, chuỗi rỗng hoặc danh sách rỗng nếu schema cho phép.
- Giá trị được cung cấp từ nhiều nguồn cùng lúc.
- Giá trị ghi đè ở phạm vi hẹp hơn.
- Thay đổi trong lúc hệ thống đang chạy.

Với cấu hình có tác dụng phụ, cần kiểm thử cả kết quả lẫn hành vi chuyển trạng thái: tài nguyên nào được tạo, tài nguyên nào bị đóng, rollback có khả thi không và hệ thống phản ứng ra sao khi bước áp dụng thất bại.

## 15. Checklist thiết kế khóa và ngữ nghĩa cấu hình

1. Khóa có tên ổn định, namespace rõ và không nhập nhằng không?
2. Kiểu giá trị, đơn vị và định dạng có được khai báo rõ không?
3. Giá trị thiếu, `null`, rỗng và mặc định có ý nghĩa riêng được mô tả không?
4. Phạm vi áp dụng là toàn hệ thống, môi trường, tenant, tài nguyên hay request?
5. Ai được quyền sửa và phạm vi nào được phép ghi đè?
6. Thứ tự ưu tiên giữa file, environment, command line và nguồn từ xa là gì?
7. Map, list và scalar được merge theo quy tắc nào?
8. Giá trị là hard limit, desired value hay hint?
9. Cấu hình có schema, validation kiểu, range và cross-field không?
10. Khóa không biết hoặc đã deprecated được xử lý thế nào?
11. Thay đổi có hiệu lực lúc startup, reload hay qua controller reconcile?
12. Tác dụng phụ, khả năng rollback và quan sát trạng thái đã được xác định chưa?
13. Bí mật có được tham chiếu, phân quyền và che khi log không?
14. Thay đổi schema, tên khóa, kiểu và mặc định có chính sách tương thích không?
15. Đã kiểm thử precedence, scope, merge, giá trị biên và reload chưa?

Khóa cho biết ta đang cấu hình điều gì; kiểu giá trị cho biết dữ liệu được diễn giải ra sao; phạm vi cho biết cấu hình áp dụng ở đâu và ai có thể ghi đè; ngữ nghĩa cho biết hệ thống sẽ làm gì khi nhận giá trị đó. Khi bốn khía cạnh này được mô tả thành một hợp đồng nhất quán, cấu hình trở thành một đặc tả khai báo có thể kiểm tra, giải thích, thay đổi và vận hành an toàn.
