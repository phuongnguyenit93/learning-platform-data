# Đơn vị thời gian, mã định danh, giới hạn kết quả và xử lý dữ liệu lớn

## Mục tiêu

Jaeger Query API cho phép tìm trace theo service, operation, khoảng thời gian, duration và tags; đồng thời lấy một trace cụ thể khi đã biết Trace ID. Khi gọi API, các lỗi thường gặp không nằm ở thuật toán truy vấn mà ở dữ liệu đầu vào: truyền timestamp theo giây thay vì micro giây, dùng duration không có đơn vị, cắt ngắn Trace ID, nhầm Span ID với Trace ID hoặc yêu cầu quá nhiều kết quả trong một truy vấn.

Với Jaeger v2, ứng dụng gửi trace qua OpenTelemetry/OTLP, Jaeger xử lý và lưu span trong storage backend, còn Query service đọc dữ liệu đã lưu. Query API là giao diện HTTP cho Search và trace detail. Để dùng API an toàn và hiệu quả, cần hiểu đơn vị thời gian, định dạng ID, ý nghĩa của `limit` và cách chia truy vấn khi dữ liệu lớn.

Sau bài học, bạn có thể:

- Truyền `start` và `end` bằng Unix epoch microseconds.
- Dùng duration string có đơn vị cho `minDuration` và `maxDuration`.
- Phân biệt Trace ID và Span ID, đồng thời giữ nguyên ID khi gọi API.
- Tìm kiếm trace bằng service, operation, tags, time range và duration.
- Lấy một trace cụ thể qua endpoint Trace ID.
- Hiểu `limit` giới hạn số trace trả về và ảnh hưởng của server/storage limits.
- Chia truy vấn lớn theo time window và filter để giảm tải.
- Xử lý kết quả lớn theo từng phần, khử trùng lặp và ghi nhận giới hạn của dữ liệu.

## Các endpoint Query API thường dùng

Jaeger Query cung cấp một số endpoint HTTP phổ biến:

| Endpoint | Mục đích |
|---|---|
| `GET /api/services` | Liệt kê service có dữ liệu trong storage |
| `GET /api/operations?service=...` | Liệt kê operation của một service |
| `GET /api/traces` | Tìm trace theo điều kiện Search |
| `GET /api/traces/{traceID}` | Lấy trace theo Trace ID đã biết |
| `GET /api/dependencies` | Lấy dữ liệu quan hệ service nếu backend/deployment hỗ trợ |

Địa chỉ gốc thường là Query service, ví dụ `http://localhost:16686`. Trong Kubernetes, truy cập qua DNS của Jaeger Query Service hoặc gateway nội bộ. Nếu reverse proxy đặt Jaeger dưới một base path, phải thêm prefix đó vào endpoint. Không giả định cổng hoặc base path giống nhau ở mọi deployment.

Search API phù hợp để tìm một tập trace. Trace ID endpoint phù hợp khi đã có một ID từ log, alert, ticket hoặc một trace khác. Nếu chỉ có Span ID, trước tiên cần xác định Trace ID chứa span đó; Span ID riêng lẻ không thay thế Trace ID trong endpoint lấy trace.

## Đơn vị thời gian của Query API

### `start` và `end` dùng Unix epoch microseconds

Các tham số `start` và `end` của Search API là timestamp Unix tính bằng **micro giây (µs)** kể từ epoch UTC `1970-01-01T00:00:00Z`.

Không truyền trực tiếp:

- Unix seconds (10 chữ số) như `1735689600`.
- Unix milliseconds (13 chữ số) như `1735689600000`.
- Chuỗi ngày giờ ISO 8601 như `2025-01-01T00:00:00Z`.

Ví dụ, khoảng từ `2025-01-01 00:00:00 UTC` tới `2025-01-01 01:00:00 UTC`:

```text
start = 1735689600000000
end   = 1735693200000000
```

Đây là microseconds, tương đương epoch seconds nhân với 1.000.000. Nếu truyền giá trị milliseconds, Query sẽ diễn giải thành một thời điểm khác rất xa so với dự định và thường trả về rỗng.

### Chuyển đổi timestamp

Khi xây dựng client, hãy chuyển thời gian UTC sang epoch microseconds bằng thư viện thời gian của ngôn ngữ. Không tự cắt chuỗi ngày giờ hoặc nhân một giá trị chưa xác định đơn vị.

Ví dụ trong Go:

```go
start := time.Date(2025, 1, 1, 0, 0, 0, 0, time.UTC)
end := start.Add(time.Hour)

startMicros := start.UnixMicro()
endMicros := end.UnixMicro()
```

Ví dụ trong Java:

```java
Instant start = Instant.parse("2025-01-01T00:00:00Z");
Instant end = start.plus(Duration.ofHours(1));

long startMicros = start.getEpochSecond() * 1_000_000L
        + start.getNano() / 1_000;
long endMicros = end.getEpochSecond() * 1_000_000L
        + end.getNano() / 1_000;
```

Ví dụ dùng `curl`:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'start=1735689600000000' \
  --data-urlencode 'end=1735693200000000' \
  --data-urlencode 'limit=20'
```

### Timezone và ranh giới truy vấn

Unix timestamp không chứa timezone riêng; nó biểu diễn một thời điểm tuyệt đối. Hãy chuyển thời gian từ UI, log hoặc dashboard về UTC epoch microseconds trước khi gọi API. Nếu người vận hành nhập giờ địa phương, cần biết timezone và offset của thời điểm đó, đặc biệt khi điều tra dữ liệu qua nhiều region.

Khi chia một khoảng lớn thành nhiều cửa sổ, dùng các khoảng liên tiếp và ghi rõ start/end của từng cửa sổ. Có thể chừa một overlap nhỏ để tránh bỏ sót trace nằm sát ranh giới do độ chính xác timestamp hoặc cách backend áp dụng điều kiện. Nếu có overlap, khử trùng lặp theo Trace ID khi hợp nhất kết quả.

## Duration string và đơn vị

Khác với `start` và `end`, các tham số `minDuration` và `maxDuration` dùng duration string có đơn vị. Ví dụ:

| Giá trị | Ý nghĩa |
|---|---|
| `250us` | 250 micro giây |
| `10ms` | 10 mili giây |
| `500ms` | 500 mili giây |
| `2s` | 2 giây |
| `3m` | 3 phút |
| `1h` | 1 giờ |

Định dạng duration của Jaeger dựa trên cú pháp duration mà API sử dụng; các đơn vị thông dụng gồm `ns`, `us`, `ms`, `s`, `m`, `h`. Dùng hậu tố ASCII `us` cho microseconds để tránh lỗi encoding của ký tự `µ`. Không nhập số trần như `500` vì không thể xác định đơn vị.

Ví dụ tìm trace của checkout kéo dài ít nhất 500 ms và không quá 3 giây:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'minDuration=500ms' \
  --data-urlencode 'maxDuration=3s' \
  --data-urlencode 'limit=50'
```

Duration filter áp dụng cho thời lượng trace trong Search, không phải bộ lọc duration độc lập cho mọi span. Trace duration là khoảng bao phủ các span của trace; không cộng duration của span cha và span con vì chúng có thể chồng lấn.

Nếu đặt cả Min và Max, hãy bảo đảm Min không lớn hơn Max. Nếu kết quả rỗng, thử bỏ một ngưỡng rồi kiểm tra lại service và time range trước khi kết luận không có trace.

## Trace ID và Span ID

### Trace ID

Trace ID định danh một trace phân tán. Theo mô hình OpenTelemetry hiện đại, Trace ID có 16 byte (128 bit), thường biểu diễn bằng 32 ký tự hexadecimal. Jaeger cũng có thể gặp trace ID định dạng 64-bit từ hệ thống hoặc dữ liệu cũ; khi đó giá trị hiển thị có thể ngắn hơn. Luôn dùng chính xác ID mà Jaeger trả về hoặc hiển thị, không tự thêm/bớt ký tự để ép độ dài.

Endpoint lấy trace dùng Trace ID:

```text
GET /api/traces/{traceID}
```

Ví dụ:

```bash
curl 'http://localhost:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736'
```

Trace ID thường được biểu diễn bằng hexadecimal không có dấu gạch nối. Khi lấy từ log hoặc URL, loại bỏ whitespace hoặc dấu câu chỉ khi chắc chắn chúng không thuộc giá trị ID. Không cắt ID về 16 ký tự cuối; thao tác đó có thể trỏ tới trace khác hoặc không tìm thấy dữ liệu.

### Span ID

Span ID định danh một span bên trong trace. Theo OpenTelemetry, Span ID có 8 byte (64 bit), thường biểu diễn bằng 16 ký tự hexadecimal. Nhiều span trong cùng một trace có các Span ID khác nhau nhưng cùng Trace ID.

Jaeger Search API không dùng Span ID làm thay thế cho Trace ID trong đường dẫn `/api/traces/{traceID}`. Nếu log ứng dụng chỉ có Span ID, cần lấy Trace ID cùng context log hoặc tìm trong trace đã biết. Khi phân tích trace detail, dùng Span ID để xác định operation cụ thể, còn Trace ID để lấy toàn bộ trace.

### Parent Span ID

Parent Span ID chỉ ra span cha trực tiếp của một span con. Root span thường không có parent. Span link là tham chiếu tới context khác và không thay đổi Parent Span ID. Khi điều tra một span cụ thể, nên ghi lại cả Trace ID, Span ID và Parent Span ID để tái lập quan hệ.

| Mã định danh | Định danh đối tượng | Phạm vi |
|---|---|---|
| Trace ID | Toàn bộ trace | Dùng để lấy trace qua Query API |
| Span ID | Một operation/span | Dùng để nhận diện span bên trong trace |
| Parent Span ID | Span cha trực tiếp | Dùng để tái dựng cây parent-child |

Không dùng Trace ID làm metric label vì cardinality sẽ tăng rất nhanh. Có thể ghi Trace ID trong log hoặc exemplar để liên kết metric với trace khi backend hỗ trợ.

## Tìm kiếm trace và mã hóa query parameters

Search API thường nhận các điều kiện:

- `service`: tên service đã được ghi trong `service.name`.
- `operation`: tên operation/span được truy vấn.
- `start`, `end`: khoảng thời gian theo Unix epoch microseconds.
- `lookback`: khoảng thời gian tương đối nếu dùng cách tìm kiếm theo lookback.
- `minDuration`, `maxDuration`: giới hạn duration của trace.
- `tags`: JSON object các tag/attribute cần lọc.
- `limit`: số trace tối đa muốn nhận.

Không phải backend storage nào cũng có cùng khả năng tìm kiếm mọi tag; hiệu năng và semantics phụ thuộc storage implementation cùng dữ liệu được index. Hãy xác nhận tên service, operation và attribute thực tế từ trace trước khi tạo truy vấn tự động.

### Mã hóa tags

`tags` là JSON object được truyền trong query string. Dùng `--data-urlencode` để mã hóa dấu ngoặc, dấu nháy, dấu cách và ký tự đặc biệt:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=payment-service' \
  --data-urlencode 'tags={"error":"true"}' \
  --data-urlencode 'limit=20'
```

`error=true` chỉ là ví dụ. Trong dữ liệu thực tế, key có thể là `error`, `http.status_code`, `http.response.status_code` hoặc một attribute khác tùy instrumentation và semantic convention. Kiểm tra span detail trước khi dùng tags. Giá trị JSON cần có kiểu phù hợp với dữ liệu được lưu; chuỗi `"500"` có thể khác giá trị số `500`.

### Truy vấn kết hợp điều kiện

Ví dụ tìm trace của `checkout-service`, operation `POST /orders`, trong một giờ và duration từ 500 ms:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'operation=POST /orders' \
  --data-urlencode 'start=1735689600000000' \
  --data-urlencode 'end=1735693200000000' \
  --data-urlencode 'minDuration=500ms' \
  --data-urlencode 'limit=100'
```

Mỗi điều kiện bổ sung có thể giảm số kết quả nhưng cũng có thể loại trace cần tìm nếu giá trị sai. Khi query trả rỗng, nới từng filter một: bỏ tags, bỏ operation, giảm Min Duration rồi mở rộng time range. Cách này xác định điều kiện nào đang loại kết quả.

## Ý nghĩa và giới hạn của `limit`

`limit` là số lượng trace tối đa mà Search API được yêu cầu trả về. Nó không phải:

- Số span tối đa trong một trace.
- Số document storage sẽ đọc.
- Số byte tối đa của HTTP response.
- Cursor hoặc offset để tiếp tục trang kế tiếp.
- Bảo đảm truy vấn đã bao phủ toàn bộ dữ liệu phù hợp.

Ví dụ `limit=100` yêu cầu tối đa 100 trace phù hợp. Một trace có thể chứa hàng nghìn span, vì vậy response vẫn có thể lớn. Query service hoặc storage backend cũng có thể áp dụng giới hạn riêng; kết quả thực tế có thể ít hơn limit do dữ liệu, query limits hoặc backend behavior.

Không tăng limit vô hạn để lấy “mọi trace”. Một response lớn có thể gây:

- Query latency và storage load tăng.
- Memory pressure ở Query service và client.
- HTTP response lớn, timeout hoặc proxy limit.
- JSON parsing tốn CPU và bộ nhớ.
- UI/browser khó render một lượng trace hoặc span quá lớn.

Chọn limit nhỏ đủ cho câu hỏi điều tra, sau đó thu hẹp truy vấn hoặc chia thành nhiều cửa sổ thời gian. Nếu cần phân tích thống kê toàn bộ traffic, dùng metrics/histogram hoặc hệ thống phân tích dữ liệu phù hợp thay vì tải mọi trace qua một response Search.

## Xử lý dữ liệu lớn khi Search API không có cursor

Search API cổ điển của Jaeger dùng điều kiện thời gian và `limit`; không nên giả định có `offset` hoặc page token để lấy trang tiếp theo. Nếu response chạm limit, có thể còn trace phù hợp chưa được trả về. Để lấy dữ liệu theo phạm vi lớn, chia truy vấn thành các time window nhỏ và filter rõ ràng.

### Chia time window

Giả sử cần khảo sát 24 giờ. Thay vì một truy vấn 24 giờ với limit lớn, chia thành 24 cửa sổ một giờ hoặc các cửa sổ nhỏ hơn tùy lưu lượng:

```text
Window 1: [00:00, 01:00)
Window 2: [01:00, 02:00)
Window 3: [02:00, 03:00)
...
Window 24: [23:00, 24:00)
```

Mỗi cửa sổ có `start` và `end` theo epoch microseconds. Nếu một cửa sổ vẫn chạm limit, chia nhỏ thêm, ví dụ một giờ thành 15 phút. Ghi lại cửa sổ nào đã hoàn tất, số trace nhận được và truy vấn đã dùng.

### Thu hẹp theo service và operation

Nếu một hệ thống có nhiều service, chia truy vấn theo service hoặc operation. Không gửi một truy vấn rộng không có filter rồi mong storage trả một tập nhỏ. Một truy vấn có service cụ thể, time range hẹp và duration phù hợp thường rẻ hơn nhiều so với tìm kiếm toàn cluster.

### Dùng Trace ID để lấy detail

Khi Search trả về các Trace ID cần phân tích, dùng endpoint `/api/traces/{traceID}` để lấy từng trace cụ thể. Việc tách Search và detail giúp client chỉ tải trace mà người điều tra thật sự cần mở. Nếu trace rất lớn, response detail vẫn có thể nặng; xử lý tuần tự và tránh mở hàng trăm trace song song.

### Khử trùng lặp khi có overlap

Nếu time windows chồng lấn để tránh bỏ sót tại ranh giới, một trace có thể xuất hiện ở hai cửa sổ. Hợp nhất theo Trace ID và giữ lại metadata nguồn truy vấn. Không dùng Span ID làm khóa toàn trace vì mỗi trace có nhiều span.

### Không coi `limit` là phân trang

Nếu một cửa sổ có hơn limit trace phù hợp, API không cung cấp bằng chứng rằng các trace còn lại sẽ được lấy bằng cách gọi lại cùng query. Lặp lại nguyên truy vấn có thể trả cùng tập kết quả. Chia time window hoặc thêm điều kiện filter để thu hẹp tập dữ liệu; nếu cần export đầy đủ với quy mô lớn, cân nhắc cơ chế export/bulk phù hợp với storage backend thay vì phụ thuộc Search API.

## Ví dụ xử lý kết quả bằng command line

### Lưu response vào file

Với response vừa phải, lưu JSON ra file để không giữ toàn bộ nội dung trong terminal:

```bash
curl --fail --silent --show-error --get \
  'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'start=1735689600000000' \
  --data-urlencode 'end=1735693200000000' \
  --data-urlencode 'limit=100' \
  --output traces.json
```

Sau đó kiểm tra cấu trúc response bằng `jq`:

```bash
jq '.data | length' traces.json
jq -r '.data[].traceID' traces.json
```

Tên field response có thể khác theo API version/representation; hãy kiểm tra một response mẫu trước khi viết script phụ thuộc schema. Không đưa response chứa attributes nhạy cảm lên dịch vụ công cộng.

### Lấy trace theo ID

```bash
trace_id='4bf92f3577b34da6a3ce929d0e0e4736'
curl --fail --silent --show-error \
  "http://localhost:16686/api/traces/${trace_id}" \
  --output "trace-${trace_id}.json"
```

Đảm bảo ID được lấy từ kết quả Search hoặc log đáng tin cậy. Nếu API đặt sau proxy và có authentication, thêm header phù hợp. Tránh ghi token vào command history hoặc file kết quả.

### Xử lý response lớn

- Giới hạn số request đồng thời để không làm Query/storage quá tải.
- Ghi từng cửa sổ ra file riêng, kèm start/end và filter trong tên hoặc metadata.
- Parse tuần tự hoặc streaming nếu công cụ hỗ trợ.
- Chỉ giữ các trường cần phân tích khi xuất dữ liệu tổng hợp.
- Khử trùng lặp theo Trace ID nếu các cửa sổ overlap.
- Xóa file tạm theo chính sách dữ liệu của tổ chức sau khi hoàn thành.

## Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Search trả rỗng dù biết có trace | `start`/`end` dùng seconds hoặc milliseconds thay vì microseconds | Kiểm tra độ lớn timestamp và chuyển đổi lại |
| Kết quả nằm ngoài thời điểm mong đợi | Timezone hoặc epoch conversion sai | Chuyển thời gian về UTC rồi tính epoch microseconds |
| Không tìm thấy khi dùng Min/Max Duration | Thiếu hậu tố hoặc dùng sai đơn vị | Dùng `250ms`, `1s`, `2m` thay vì số trần |
| API báo ID không hợp lệ hoặc không tìm thấy | Trace ID bị cắt, có dấu gạch nối hoặc lấy nhầm Span ID | Dùng nguyên Trace ID từ Jaeger/log context |
| Search trả ít trace hơn limit | Dữ liệu phù hợp ít hơn, storage giới hạn hoặc query filters quá chặt | Bỏ từng filter và kiểm tra service/time range |
| Search luôn trả đúng số trace bằng limit | Có thể tập kết quả bị cắt tại giới hạn | Chia time window hoặc thêm service/operation filter |
| Tăng limit làm Query timeout | Response lớn hoặc storage scan tốn kém | Giảm time range, thêm filter và giới hạn concurrency |
| Trace detail quá lớn | Một trace có nhiều span/attributes/events | Lấy từng trace, giảm số trace mở đồng thời và xem lại instrumentation |
| Tags filter không có kết quả | Key/value hoặc kiểu dữ liệu không khớp span | Mở span detail và kiểm tra attributes thực tế |
| Kết quả trùng giữa các truy vấn | Time windows overlap hoặc cùng trace xuất hiện ở nhiều filter | Deduplicate theo Trace ID |
| Truy vấn theo operation không khớp | Operation name khác route/method dự đoán | Gọi `/api/operations` và kiểm tra span name thực tế |
| Service không có trong danh sách | Không có span được lưu trong time range hoặc `service.name` khác | Tìm rộng hơn và kiểm tra resource attributes |

Quy trình khoanh vùng:

1. Kiểm tra endpoint và base path của Query service.
2. Xác nhận service/operation từ API hoặc UI.
3. Kiểm tra `start`/`end` là epoch microseconds UTC.
4. Bỏ duration và tags filter để xác nhận dữ liệu cơ bản.
5. Kiểm tra Trace ID có nguyên vẹn và đúng định dạng được trả về.
6. Giảm limit, time range và concurrency nếu Query quá tải.
7. Chia cửa sổ nhỏ hơn nếu kết quả chạm limit.
8. Đối chiếu storage health, retention và sampling nếu dữ liệu vẫn thiếu.

## Thực hành có hướng dẫn

### Bài 1: tìm trace bằng thời gian chính xác

1. Chọn một time range UTC một giờ có trace đã biết.
2. Chuyển start/end sang Unix epoch microseconds.
3. Gọi `/api/traces` với service và limit nhỏ.
4. So sánh kết quả với cùng khoảng thời gian trong Jaeger UI.
5. Thử truyền timestamp milliseconds trong môi trường test và quan sát kết quả sai.

### Bài 2: dùng Trace ID và Span ID

1. Lấy Trace ID từ kết quả Search.
2. Gọi `/api/traces/{traceID}`.
3. Chọn một span trong trace và ghi Span ID cùng Parent Span ID.
4. Xác nhận Span ID không thay thế Trace ID trong endpoint.
5. Dùng các ID để ghi lại đường đi của operation.

### Bài 3: xử lý kết quả chạm limit

1. Tìm trace theo service trong một khoảng thời gian rộng với limit nhỏ.
2. Ghi nhận khi kết quả chạm limit.
3. Chia time range thành các cửa sổ nhỏ hơn.
4. Nếu cần, lọc theo operation hoặc duration.
5. Hợp nhất kết quả và khử trùng lặp theo Trace ID.
6. So sánh tổng số trace với từng cửa sổ và ghi rõ giới hạn truy vấn.

### Bài 4: kiểm tra duration và tags

1. Tìm trace có `minDuration=500ms`.
2. Thêm `maxDuration=3s`.
3. Mở trace mẫu để xác nhận duration tổng thể.
4. Xem span attributes để chọn tag filter đúng.
5. Gọi lại API với JSON tags đã URL-encode.

**Kết quả mong đợi:** xây dựng được truy vấn đúng đơn vị, lấy trace bằng ID chính xác và xử lý tập dữ liệu lớn bằng các cửa sổ nhỏ có thể tái lập.

## Checklist trước khi đưa Query API vào script

- [ ] Base URL và path của Jaeger Query đúng với deployment.
- [ ] `start` và `end` là Unix epoch microseconds, không phải seconds/milliseconds.
- [ ] Timestamp được tính từ UTC hoặc timezone đã xác định.
- [ ] `minDuration` và `maxDuration` có hậu tố đơn vị.
- [ ] Min Duration không lớn hơn Max Duration.
- [ ] Trace ID được giữ nguyên từ nguồn, không cắt hoặc tự chuyển định dạng.
- [ ] Span ID không bị dùng nhầm làm Trace ID.
- [ ] Service và operation khớp dữ liệu span thực tế.
- [ ] Tags JSON được URL-encode và key/value đã được xác minh.
- [ ] `limit` được xem là số trace tối đa, không phải pagination token.
- [ ] Query time range và limit phù hợp với storage capacity.
- [ ] Truy vấn lớn được chia time window và filter rõ ràng.
- [ ] Kết quả overlap được khử trùng lặp theo Trace ID.
- [ ] Client giới hạn concurrency, timeout và response size.
- [ ] Script lưu lại điều kiện truy vấn để tái lập điều tra.

## Nguyên tắc ghi nhớ

Jaeger Search API dùng `start` và `end` theo Unix epoch microseconds; `minDuration` và `maxDuration` dùng duration string có đơn vị. Trace ID định danh toàn trace và được dùng trong `/api/traces/{traceID}`; Span ID định danh một span bên trong trace. `limit` giới hạn số trace trả về, không phải số span hay cursor phân trang. Khi dữ liệu lớn, thu hẹp service/operation/tags, chia time range thành cửa sổ nhỏ, lấy detail theo Trace ID và khử trùng lặp khi cần. Luôn ghi lại đơn vị, filter và giới hạn truy vấn để kết quả có thể tái lập.

## Tài liệu tham khảo

- [Jaeger Query Service APIs](https://www.jaegertracing.io/docs/2.23/apis/) — Search API, Trace ID lookup và các endpoint Query.
- [Jaeger v2 Query Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình Query service và giới hạn truy vấn.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/) — Trace ID, Span ID và mô hình span.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — định dạng và quan hệ trace/span.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — truyền Trace Context giữa service.
