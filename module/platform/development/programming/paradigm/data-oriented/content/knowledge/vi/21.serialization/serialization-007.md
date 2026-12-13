# Đọc từng phần và chỉ giải mã các trường cần dùng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **đọc toàn bộ**, **đọc tuần tự theo luồng** (*streaming*), **phân tích cú pháp tăng dần** (*incremental parsing*) và **chọn trường cần dùng** (*projection/selective decoding*).
2. Giải thích vì sao xử lý một tài liệu lớn theo luồng không nhất thiết chỉ giải mã các trường cần thiết; ngược lại, projection không tự làm đầu vào trở thành một luồng có bộ nhớ hữu hạn.
3. Thiết kế hợp đồng dữ liệu, validation, giới hạn tài nguyên và quyền sở hữu buffer khi xử lý JSON, NDJSON, CSV, Protocol Buffers hoặc định dạng cột.
4. Dùng **Jackson streaming parser** của Java để xử lý từng token, giữ một projection nhỏ và bỏ qua cấu trúc JSON không dùng bằng `skipChildren()`.
5. Đối chiếu với cách parse cả JSON thành object tree, chỉ rõ chi phí heap, GC, độ trễ tới kết quả đầu tiên và đánh đổi tính đơn giản.
6. Xây pipeline streaming có **bounded memory, backpressure, cancellation, xử lý lỗi, checkpoint và idempotency** mà không vô tình công bố dữ liệu chưa được kiểm tra.
7. Hiểu giới hạn của partial decoding đối với **JSON cấu trúc lồng nhau, text UTF-8 bị chia ở giữa byte, records dài không giới hạn, trường lặp, schema evolution** và input không tin cậy.
8. Phân biệt **field projection** với **predicate pushdown, row-group pruning, column projection, compression/decompression** trong những định dạng lưu trữ có cấu trúc.
9. Kiểm thử correctness và đo hiệu năng theo workload: bytes phải đọc, lượng dữ liệu thực sự giải mã, allocation, throughput, p95/p99, CPU, GC và memory peak.

---

## 1. Vấn đề: chỉ cần ba trường nhưng dữ liệu có hàng trăm trường

Một dịch vụ phân tích nhận bản ghi sự kiện bán hàng. Mỗi record có thể chứa nhiều dữ liệu:

```json
{
  "eventId": "evt-401",
  "type": "purchase",
  "country": "VN",
  "amountCents": 12500,
  "occurredAt": "2026-01-20T09:00:00Z",
  "customer": {
    "name": "Ví dụ",
    "email": "example@example.test",
    "preferences": ["a", "b", "c"]
  },
  "device": {
    "model": "phone",
    "diagnostics": {"samples": [11, 12, 13]}
  },
  "metadata": {
    "traceId": "a1",
    "tags": ["campaign", "mobile"]
  }
}
```

Yêu cầu nghiệp vụ chỉ là:

> Tính **tổng số tiền** từ những sự kiện có `type="purchase"` và `country="VN"`, với tiền ở đơn vị **cent**.

Dữ liệu cần cho phép tính là:

- `type` để lọc loại sự kiện.
- `country` để lọc quốc gia.
- `amountCents` để tính tổng cho sự kiện phù hợp.

Các trường `customer`, `device`, `metadata` và `eventId` không cần materialize thành object ứng dụng cho phép tính này. Nếu tải một tập JSON lớn vào cấu trúc đối tượng rồi tạo thêm bản sao các DTO, chương trình có thể tăng heap, allocation và áp lực GC mà không đổi kết quả.

Đây là trường hợp tiêu biểu của **“Đọc từng phần và chỉ giải mã các trường cần dùng”** thuộc chương **Tuần tự hóa** của module **DATA_ORIENTED_PROGRAMMING**.

### 1.1. Liên hệ với tư duy lấy dữ liệu làm trung tâm

**Data-Oriented Programming (DOP)** hỏi: “Hợp đồng dữ liệu là gì, phép biến đổi cần input nào, những lỗi nào phải phân biệt và trạng thái thay đổi ở đâu?”.

**Data-Oriented Design (DOD)** hỏi thêm: “Mỗi record chiếm bao nhiêu byte? Bộ nhớ có cục bộ không? Có thể giảm object allocations, giảm bytes phải chạm và xử lý nhiều phần tử liên tục hay không?”.

Cả hai đều gợi ý:

1. Làm rõ schema và những trường **thực sự cần dùng**.
2. Đọc theo đơn vị phù hợp thay vì dựng toàn bộ object graph.
3. Giữ một phép xử lý thuần hoặc accumulator có hợp đồng rõ.
4. Kiểm tra tài nguyên, tính đúng và thời điểm công bố kết quả.
5. Chỉ tối ưu sâu hơn khi profiler cho biết phần giải mã là nút thắt.

### 1.2. Những điều không được ngầm khẳng định

- “Bỏ qua trường JSON” **không có nghĩa** không cần đọc bytes của nó.
- “Streaming” **không có nghĩa** RAM chắc chắn \(O(1)\) khi một record hoặc chuỗi có thể dài vô hạn.
- “Chỉ chọn ba trường” **không có nghĩa** ba trường đó luôn xuất hiện theo một thứ tự cố định.
- “Không dựng object” **không có nghĩa** mọi parser không cấp phát gì.
- “Chọn trường cần dùng” **không thay thế** validation, phân quyền, kiểm tra schema và bảo vệ dữ liệu nhạy cảm.
- “Đầu ra đã tính được” **không có nghĩa** toàn bộ input đã hợp lệ hoặc transaction có thể commit ngay.

---

## 2. Bốn công việc rất dễ bị đánh đồng

Một pipeline giải mã thường gồm các bước:

```mermaid
flowchart LR
  A["Nguồn bytes<br/>file/network/object storage"] --> B["I/O + decompress"]
  B --> C["UTF-8 / binary framing"]
  C --> D["Tokenize / parse structure"]
  D --> E["Select fields + validate"]
  E --> F["Build projection<br/>hoặc cập nhật accumulator"]
  F --> G["Compute / publish"]
```

Ta cần phân biệt **phải thực hiện bước nào** với **có phải tạo một object đầy đủ cho mỗi record hay không**.

### 2.1. Đọc toàn bộ (*eager full read*)

Ví dụ pseudo-code:

```text
bytes = readEntireFile()
document = parseJsonTree(bytes)
events = document["events"]

for each event:
    if event.type == purchase and event.country == VN:
        sum += event.amountCents
```

Đơn giản, tiện cho truy cập lại nhiều lần và random access. Nhưng phải giữ input và/hoặc cây đối tượng trong bộ nhớ ở một hay nhiều giai đoạn, tùy API.

### 2.2. Đọc theo luồng (*streaming input*)

```text
open input stream
while còn dữ liệu:
    nhận chunk / record kế tiếp
    xử lý
    không giữ toàn bộ record trước đó
```

Thường giảm **bộ nhớ lưu toàn bộ dataset**. Tuy nhiên một lời gọi parser có thể vẫn dựng object đầy đủ cho **mỗi record**. Nếu từng record rất lớn thì bộ nhớ vẫn có thể tăng.

### 2.3. Parsing tăng dần (*incremental parsing*)

Parser giữ trạng thái giữa các phần đầu vào:

```text
chunk 1: {"type":"pur
chunk 2: chase","country":"VN","amountC
chunk 3: ents":12500}
```

Parser phải nhận ra đây là **một chuỗi JSON và một key bị chia qua các chunk**, không được coi mỗi chunk là một JSON độc lập.

Streaming đọc bytes và incremental parsing **có liên quan nhưng không đồng nhất**. Một API có thể nhận `InputStream` và tự quản lý buffer bên trong; một API khác yêu cầu caller feed từng chunk kèm cơ chế parser state.

### 2.4. Selective decoding / projection

Ta chỉ dựng:

```java
record PurchaseProjection(
    String type,
    String country,
    long amountCents
) {}
```

hoặc **thậm chí không tạo record**, mà cập nhật một accumulator khi thấy các trường liên quan.

Projection là quyết định **dữ liệu nào chuyển thành giá trị miền**. Nó không nhất thiết giảm bytes vật lý phải đọc đối với một JSON tuần tự: parser vẫn phải đi qua phần nội dung không dùng để tìm vị trí record tiếp theo.

### 2.5. Bảng so sánh

| Chiến lược | Giữ cả dataset? | Dựng tất cả field? | Có thể dừng sau một record? | Truy cập ngẫu nhiên |
|---|---|---|---|---|
| Full read + JSON tree | Thường có | Thường có | Không, đã nạp toàn bộ | Thuận tiện |
| InputStream + parse mỗi record thành object đầy đủ | Không nhất thiết | **Có, trong từng record** | Có khi record framing hỗ trợ | Không tự nhiên |
| Streaming token parser + projection | Không cần | **Không** | Có khi ranh giới record được xác định | Khó |
| Columnar format + projected columns | Tùy reader/batch | Chỉ cột được yêu cầu nếu format/reader hỗ trợ | Có | Row group/offset/index có thể hỗ trợ |
| Lazy object/view | Tùy cache/lifetime | Giải mã khi được yêu cầu | Tùy | Có thể, nhưng cần quản lý lifetime |

**Mục tiêu của bài:** kết hợp **streaming** với **projection** để tránh giữ cả tập dữ liệu và tránh materialize những trường không cần cho hot path.

## 3. Phải hiểu format trước khi quyết định “bỏ qua”

### 3.1. JSON là cấu trúc lồng nhau, không phải danh sách bytes có offset cố định

Để bỏ qua:

```json
"customer": {"name":"A", "preferences":[{"key":"x"}, {"key":"y"}]}
```

parser phải nhận đúng ranh giới object, array, string và escape sequences. Dùng `indexOf("}")` hoặc regex tìm dấu ngoặc đóng **không an toàn** vì chuỗi có thể chứa ký tự `}` được escape hoặc nhiều mức lồng nhau.

### 3.2. Binary định dạng có length-prefix/tag có thể bỏ qua khác JSON

Trong một định dạng nhị phân có cấu trúc:

```text
[tag][length][payload][tag][length][payload]...
```

nếu field không cần có độ dài được mã hóa hợp lệ, reader có thể **nhảy qua bytes payload** mà không phải giải mã giá trị bên trong. Nhưng nó vẫn phải:

- Đọc tag và length.
- Kiểm tra length không vượt phạm vi record/buffer.
- Kiểm tra overflow khi tính offset.
- Tôn trọng checksum và quy tắc hợp lệ của format.
- Bảo vệ trường hợp record bị cắt ngắn hoặc length độc hại.

Không tự áp dụng cách nhảy offset của TLV cho JSON text hoặc một format không có length-prefix.

### 3.3. Dữ liệu nén là một ranh giới khác

Nếu file JSON lớn được gzip nguyên file, muốn tới record cuối thường phải **giải nén luồng các bytes trước đó** (trừ khi format/index có cơ chế random access được thiết kế riêng).

Projection JSON sau khi giải nén có thể giảm object allocations, nhưng không tự tránh CPU decompression. Với một số format cột, các page/cột và codec độc lập có thể cho phép đọc/chỉ giải nén phần được yêu cầu. Kết quả phụ thuộc **layout vật lý và reader**, không chỉ cú pháp truy vấn.

### 3.4. Một tài liệu JSON và NDJSON không giống nhau

- Một **JSON document** có thể chứa một object lớn với mảng `events`, xuống dòng tuỳ ý.
- **NDJSON** (*newline-delimited JSON*) chứa **một JSON value hoàn chỉnh trên mỗi dòng**, thường là object, phân tách bằng line ending.
- Một JSON document được pretty-print với nhiều dòng **không phải NDJSON**.
- Một chuỗi JSON có newline nội bộ phải encode thành escape, không đưa newline nguyên làm nội dung string.

Parser cho NDJSON có thể quản lý mỗi record độc lập. Parser cho document lớn phải theo dõi cấu trúc chung và thứ tự field.

## 4. Thiết kế hợp đồng trước khi viết parser tối ưu

Dùng một JSON envelope cho ví dụ xuyên suốt:

```json
{
  "schemaVersion": 1,
  "generatedAt": "2026-12-01T10:00:00Z",
  "events": [
    {
      "eventId": "e-1",
      "type": "purchase",
      "country": "VN",
      "amountCents": 12500,
      "customer": {"name": "A", "details": {"x": [1, 2, 3]}}
    },
    {
      "eventId": "e-2",
      "type": "purchase",
      "country": "US",
      "amountCents": 9000,
      "device": {"diagnostics": [1, 2, 3]}
    },
    {
      "eventId": "e-3",
      "type": "view",
      "country": "VN",
      "metadata": {"tags": ["home"]}
    },
    {
      "eventId": "e-4",
      "type": "purchase",
      "country": "VN",
      "amountCents": 7500
    }
  ]
}
```

Yêu cầu: trả **số event đã xem**, **số purchase ở VN** và **tổng amountCents của purchase VN**.

**Kết quả kỳ vọng:** 4 events đã duyệt, 2 events được chọn, tổng **20.000 cent**.

### 4.1. Hợp đồng tối thiểu của phiên bản 1

- Root là object chứa đúng một `schemaVersion` (số nguyên 1) và đúng một mảng `events`.
- Mỗi phần tử của `events` là object.
- Mỗi event có `type` và `country` là string theo miền giá trị đã thỏa thuận.
- `amountCents` là số nguyên không âm nếu field xuất hiện; bắt buộc cho những event `purchase` ở `VN`.
- Field được chọn (`type`, `country`, `amountCents`) **không được lặp** trong cùng event. Các event có thể có field bổ sung không liên quan.
- Kết quả chỉ công bố sau khi **cả document** được parse hợp lệ, version và shape đã được xác minh.
- Phép cộng và bộ đếm không được im lặng overflow; dùng `Math.addExact` hoặc cơ chế báo lỗi tương đương.
- Không chấp nhận `"12500"` thay cho số nguyên `12500` nếu hợp đồng không cho coercion.
- Không dùng `double` cho tổng tiền nếu hợp đồng muốn số cent chính xác trong miền `long`.

### 4.2. Những gì **không** được kiểm tra trong projection này

Ví dụ này **không xác minh tính duy nhất của `eventId`**, vì `eventId` không cần cho tổng và không được materialize. Nếu nghiệp vụ yêu cầu deduplication hoặc exactly-once, phải **đọc ID và kiểm tra nó** bằng bộ nhớ/chỉ mục/trạng thái bền vững phù hợp.

Tương tự, parser bỏ qua chi tiết `customer` không có nghĩa đã:

- Validate schema nghiệp vụ của `customer`.
- Kiểm tra email, quyền riêng tư hoặc chính sách retention.
- Phát hiện mọi field lặp nếu không bật quy tắc duplicate detection phù hợp.
- Bảo đảm JSON được tạo từ một nguồn có quyền đọc hợp lệ.

**Chọn trường cần giải mã là lựa chọn phạm vi validation nghiệp vụ**, không phải miễn trừ mọi validation.

### 4.3. Tại sao vẫn cần parse toàn document?

Trong JSON, thứ tự field root không được xem là một hợp đồng API mặc định. `schemaVersion` có thể đứng **sau** `events`:

```json
{
  "events": [{"type":"purchase","country":"VN","amountCents":5}],
  "schemaVersion": 1
}
```

Nếu parser đã phát thông báo thanh toán hoặc ghi DB ngay khi gặp event, nó có thể thực hiện side effect **trước khi biết version hợp lệ**. Ví dụ sẽ chỉ giữ accumulator trong RAM và trả kết quả sau khi xác minh cả document. Với nghiệp vụ cần streaming side effect, phải thiết kế staging, transaction hoặc idempotency phù hợp.

## 5. Đường đọc đơn giản và đường đọc có projection

### 5.1. Full-tree parsing

Pseudo-code Java sử dụng Jackson databind:

```java
// Minh họa; yêu cầu dependency jackson-databind.
JsonNode root = objectMapper.readTree(inputStream);
long sum = 0;

for (JsonNode event : root.get("events")) {
    if ("purchase".equals(event.path("type").asText()) &&
        "VN".equals(event.path("country").asText())) {
        sum = Math.addExact(
            sum,
            event.path("amountCents").longValue()
        );
    }
}
```

Đoạn mã trên **không được dùng làm production validator**: `path(...).asText()` và `longValue()` có ngữ nghĩa giá trị mặc định/coercion tùy node; nó còn thiếu kiểm tra kiểu, trường bắt buộc, schemaVersion, overflow của input và null. Nó chỉ minh họa cách xây **toàn cây** rồi đọc những field cần thiết.

Với một JSON khổng lồ, cây `JsonNode` có thể tiêu tốn RAM lớn hơn nhiều so với bytes gốc do object nodes, strings và metadata. Nhưng khi cần tra nhiều nhánh và biến đổi phức tạp, tree API có thể đơn giản và đáng dùng.

### 5.2. Streaming token parser

Ý tưởng:

```text
root START_OBJECT
  field "schemaVersion" -> đọc số
  field "generatedAt"   -> bỏ qua value
  field "events" START_ARRAY
     event START_OBJECT
       field "type" -> đọc String nhỏ
       field "country" -> đọc String nhỏ
       field "amountCents" -> đọc long
       field "customer" START_OBJECT -> skipChildren()
       field khác -> skipChildren()
     END_OBJECT
  END_ARRAY
END_OBJECT
EOF -> trả Summary
```

Ở đây parser vẫn tiến qua dữ liệu để tìm ranh giới, nhưng **không dựng cây object cho customer/metadata**. Thay vì `List<Event>`, ta chỉ giữ một vài giá trị scalar của event đang đọc và accumulator.

### 5.3. Bộ nhớ theo kích thước **record và token**, không theo toàn dataset

Nếu parser đọc tuần tự và chỉ giữ một event projection, tổng heap có thể gần:

\[
M_{\mathrm{working}}
\approx M_{\mathrm{parser\ buffer}}
+M_{\mathrm{current\ field/token}}
+M_{\mathrm{parse\ stack}}
+M_{\mathrm{accumulator}}.
\]

Không nên kết luận “\(O(1)\) RAM tuyệt đối” vì:

- Token string có thể rất lớn nếu không giới hạn.
- Độ sâu lồng nhau có thể lớn.
- Parser có buffer riêng và có thể cấp phát giá trị string.
- Giữ `Set<ID>` để dedupe cần bộ nhớ tăng theo cardinality.
- Một accumulator theo nhóm `Map<Country,Stats>` tăng theo số quốc gia/nhóm.
- Input có thể bị giữ bởi một tầng khác (HTTP gateway/cache/byte-array read trước).

**Bộ nhớ bị chặn chỉ khi kích thước token, độ sâu, nhóm tích lũy và các buffer/queue đều được giới hạn theo hợp đồng.**

## 6. Jackson streaming API: token, vị trí và `skipChildren()`

Ví dụ Java trong bài dùng **Jackson Core** (API `JsonFactory`, `JsonParser`, `JsonToken`) ở một phiên bản có `StreamReadConstraints`, chẳng hạn dòng Jackson 2.15+. Đây là dependency bên ngoài JDK; nội dung không tuyên bố đã chạy build.

### 6.1. Những token cần phân biệt

| Token | Ý nghĩa | Cách xử lý ở ví dụ |
|---|---|---|
| `START_OBJECT` | Bắt đầu object | Parse event hoặc skip subtree |
| `END_OBJECT` | Kết thúc object | Hoàn thành event/root |
| `START_ARRAY` | Bắt đầu array | Parse events hoặc skip subtree |
| `END_ARRAY` | Kết thúc array | Hoàn thành events |
| `FIELD_NAME` | Tên thuộc tính JSON | Xác định field được chọn |
| `VALUE_STRING` | String | Kiểm tra kiểu/length, đọc `getText()` |
| `VALUE_NUMBER_INT` | Number nguyên | Đọc `getLongValue()` và kiểm tra miền |
| `VALUE_NUMBER_FLOAT` | Number dấu phẩy động | Không chấp nhận cho `amountCents` |
| `VALUE_TRUE` / `VALUE_FALSE` | Boolean | Chỉ đọc khi hợp đồng cần |
| `VALUE_NULL` | Null | Phân biệt rõ với field không có |

**Tránh coercion ngầm:** không dùng `getValueAsLong(0)` để biến string, null hoặc missing thành 0 trong một quy tắc tiền. Số 0 có thể là số tiền hợp lệ; nếu dùng làm mặc định, lỗi dữ liệu sẽ biến thành giao dịch “thành công nhưng 0 cent”.

### 6.2. Bỏ qua một subtree

Khi parser đang đứng ở token `START_OBJECT` hoặc `START_ARRAY`, `skipChildren()` có thể tiến qua cấu trúc lồng nhau và dừng tại token kết thúc tương ứng.

```java
if ("customer".equals(fieldName)) {
    parser.skipChildren();
}
```

Nếu value là scalar, `skipChildren()` thường không phải làm gì đáng kể. Sau đó vòng parser gọi `nextToken()` để đi tới field kế tiếp.

Không dùng một phép `skipChildren()` mà mong nó tự bỏ qua **toàn bộ file** hoặc tự giải nén dữ liệu. Với text JSON, parser vẫn phải tìm cấu trúc, xử lý escape syntax và xác định ranh giới token.

### 6.3. Field order và field lặp

JSON object không nên được xử lý bằng giả định “`amountCents` luôn đứng sau `type`”. Một parser theo projection cần:

- Thu thập các field được quan tâm bất kể thứ tự.
- Kiểm tra đủ field bắt buộc **khi kết thúc event**.
- Phát hiện field quan trọng bị lặp thay vì chọn giá trị “first wins”/“last wins” ngầm.
- Định nghĩa chính sách unknown fields và null.

Ví dụ `{"type":"purchase","type":"refund"}` không nên đi qua một phép xử lý tiền mà không có chính sách duplicate key; tùy parser và flag, nếu không chủ động kiểm tra, giá trị sau có thể ghi đè giá trị trước.

## 7. Ví dụ Java 17: đọc JSON lớn và chỉ materialize projection

Phần này xây dựng một ví dụ Java thực tế, dùng **Jackson Core** để parse một document JSON có mảng `events`. Nó có:

- Typed `Summary` và `ProjectedEvent`.
- Hợp đồng số nguyên chặt.
- Giới hạn độ sâu, độ dài string và độ dài số ở parser.
- Kiểm tra field trùng được chọn, missing và sai kiểu.
- Bỏ qua cây không cần qua `skipChildren()`.
- Dừng/throw khi input cắt ngắn hoặc cấu trúc sai.
- Trả kết quả **chỉ sau khi đọc hết document**, kể cả kiểm tra trailing tokens.

Đặt code của các mục `7.1` đến `7.4` nối tiếp trong một file `StreamingSalesProjection.java`. Các đoạn được thiết kế để ghép thành **một class**.

### 7.1. Khai báo và cấu hình giới hạn parser

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.StreamReadConstraints;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Objects;

public final class StreamingSalesProjection {
    private StreamingSalesProjection() {}

    private static final JsonFactory FACTORY =
        JsonFactory.builder()
            .streamReadConstraints(
                StreamReadConstraints.builder()
                    .maxNestingDepth(48)
                    .maxStringLength(16_384)
                    .maxNumberLength(40)
                    .build()
            )
            .build();

    public record Summary(
        int schemaVersion,
        long scannedEvents,
        long selectedPurchases,
        long totalAmountCents
    ) {}

    private record ProjectedEvent(
        String type,
        String country,
        Long amountCents
    ) {
        boolean matches() {
            return "purchase".equals(type)
                && "VN".equals(country);
        }
    }

    private static IOException invalid(String message) {
        return new IOException("JSON input không hợp lệ: " + message);
    }

    private static void expect(
        JsonToken actual,
        JsonToken required,
        String message
    ) throws IOException {
        if (actual != required) {
            throw invalid(message);
        }
    }
```

**Giới hạn và chú ý:**

- `maxStringLength`, `maxNumberLength` và `maxNestingDepth` chống một số tình huống input cố ý tạo token/cấu trúc khổng lồ. Cấu hình cụ thể phụ thuộc phiên bản Jackson Core có API này.
- Những giới hạn parser **không tự giới hạn tổng số bytes của document**, số record, thời gian CPU, tốc độ đầu vào hay độ lớn một array. Các giới hạn đó cần thêm ở boundary/service.
- `ProjectedEvent` giữ tối đa ba giá trị được chọn của **một event**, không giữ toàn bộ mảng `events`.
- `Long` nullable ở trong **private record** nhằm phân biệt field `amountCents` **chưa xuất hiện** với giá trị 0. Không dùng null làm API nghiệp vụ công khai không có hợp đồng.
- Nếu event có payload cực lớn, parser vẫn phải đọc/duyệt nó; độ dài token và thời gian xử lý cần được bảo vệ riêng.

### 7.2. Parse một event và bỏ qua trường không cần

```java
    private static ProjectedEvent readEvent(
        JsonParser parser
    ) throws IOException {
        expect(
            parser.currentToken(),
            JsonToken.START_OBJECT,
            "Mỗi event phải là object"
        );

        String type = null;
        String country = null;
        Long amountCents = null;

        boolean seenType = false;
        boolean seenCountry = false;
        boolean seenAmount = false;

        while (true) {
            JsonToken token = parser.nextToken();

            if (token == JsonToken.END_OBJECT) {
                break;
            }
            expect(
                token,
                JsonToken.FIELD_NAME,
                "Event phải chứa field hoặc END_OBJECT"
            );

            String field = parser.currentName();
            JsonToken valueToken = parser.nextToken();

            if (valueToken == null) {
                throw invalid("Event bị cắt ngắn sau field " + field);
            }

            switch (field) {
                case "type" -> {
                    if (seenType) {
                        throw invalid("type xuất hiện nhiều lần");
                    }
                    seenType = true;
                    expect(
                        valueToken,
                        JsonToken.VALUE_STRING,
                        "type phải là string"
                    );
                    type = parser.getText();
                    if (type.isBlank() || type.length() > 64) {
                        throw invalid("type trống hoặc quá dài");
                    }
                }
                case "country" -> {
                    if (seenCountry) {
                        throw invalid("country xuất hiện nhiều lần");
                    }
                    seenCountry = true;
                    expect(
                        valueToken,
                        JsonToken.VALUE_STRING,
                        "country phải là string"
                    );
                    country = parser.getText();
                    if (country.length() != 2
                        || !country.chars()
                            .allMatch(c -> c >= 'A' && c <= 'Z')) {
                        throw invalid("country cần 2 chữ cái A-Z");
                    }
                }
                case "amountCents" -> {
                    if (seenAmount) {
                        throw invalid(
                            "amountCents xuất hiện nhiều lần"
                        );
                    }
                    seenAmount = true;
                    expect(
                        valueToken,
                        JsonToken.VALUE_NUMBER_INT,
                        "amountCents phải là số nguyên"
                    );

                    long amount = parser.getLongValue();
                    if (amount < 0) {
                        throw invalid(
                            "amountCents phải không âm"
                        );
                    }
                    amountCents = amount;
                }
                default -> {
                    // Bỏ qua value scalar hoặc cả object/array.
                    // Không tạo JsonNode/DTO cho field không dùng.
                    parser.skipChildren();
                }
            }
        }

        if (!seenType || !seenCountry) {
            throw invalid("Event thiếu type hoặc country");
        }

        if ("purchase".equals(type)
            && "VN".equals(country)
            && !seenAmount) {
            throw invalid(
                "purchase ở VN phải có amountCents"
            );
        }

        return new ProjectedEvent(type, country, amountCents);
    }
```

**Những điều code thực hiện có chủ đích:**

- `amountCents` có thể xuất hiện trước `type` hoặc `country`. Quyết định cuối chỉ được đưa ra khi kết thúc object.
- `amountCents=0` vẫn được xem là giá trị hợp lệ.
- Giá trị `amountCents="1200"` bị từ chối, không được ép kiểu thành long.
- Giá trị `amountCents=1.5` bị từ chối bởi token không phải `VALUE_NUMBER_INT`.
- `amountCents` ngoài miền `long` làm parser báo lỗi, không silently wrap.
- `customer`, `metadata`, `device` không được materialize thành dữ liệu Java nghiệp vụ.
- Nếu field được chọn xuất hiện hai lần, code chủ động báo lỗi.
- Sự kiện không thuộc `purchase/VN` có thể thiếu `amountCents` theo hợp đồng ví dụ; không suy rằng mọi định dạng sự kiện trong thực tế áp dụng quy tắc này.

**Giới hạn:** code **không kiểm tra trùng các field không được chọn**, không bắt buộc `eventId` và không thực hiện deduplication. Những ràng buộc này phải chuyển thành bước validation khác nếu là yêu cầu nghiệp vụ hoặc an toàn.

### 7.3. Duyệt root và mảng events bằng một accumulator nhỏ

```java
    public static Summary aggregate(InputStream input)
        throws IOException {
        Objects.requireNonNull(input, "input");

        // API này nhận ownership input và đóng qua parser.
        try (JsonParser parser = FACTORY.createParser(input)) {
            expect(
                parser.nextToken(),
                JsonToken.START_OBJECT,
                "Root phải là object"
            );

            Integer schemaVersion = null;
            boolean seenVersion = false;
            boolean seenEvents = false;

            long scanned = 0;
            long selected = 0;
            long total = 0;

            while (true) {
                JsonToken token = parser.nextToken();

                if (token == JsonToken.END_OBJECT) {
                    break;
                }
                expect(
                    token,
                    JsonToken.FIELD_NAME,
                    "Root phải chứa field hoặc END_OBJECT"
                );

                String field = parser.currentName();
                JsonToken value = parser.nextToken();
                if (value == null) {
                    throw invalid("Root bị cắt ngắn ở " + field);
                }

                switch (field) {
                    case "schemaVersion" -> {
                        if (seenVersion) {
                            throw invalid(
                                "schemaVersion lặp lại"
                            );
                        }
                        seenVersion = true;
                        expect(
                            value,
                            JsonToken.VALUE_NUMBER_INT,
                            "schemaVersion phải là số nguyên"
                        );
                        schemaVersion = parser.getIntValue();
                    }
                    case "events" -> {
                        if (seenEvents) {
                            throw invalid("events lặp lại");
                        }
                        seenEvents = true;
                        expect(
                            value,
                            JsonToken.START_ARRAY,
                            "events phải là array"
                        );

                        while (true) {
                            JsonToken element = parser.nextToken();
                            if (element == JsonToken.END_ARRAY) {
                                break;
                            }
                            if (element == null) {
                                throw invalid(
                                    "Mảng events bị cắt ngắn"
                                );
                            }

                            ProjectedEvent event = readEvent(parser);
                            scanned = Math.addExact(scanned, 1);

                            if (event.matches()) {
                                selected =
                                    Math.addExact(selected, 1);
                                total = Math.addExact(
                                    total,
                                    event.amountCents()
                                );
                            }
                        }
                    }
                    default -> parser.skipChildren();
                }
            }

            if (!seenVersion || schemaVersion != 1) {
                throw invalid(
                    "Thiếu hoặc không hỗ trợ schemaVersion"
                );
            }
            if (!seenEvents) {
                throw invalid("Thiếu events");
            }
            if (parser.nextToken() != null) {
                throw invalid(
                    "Có token thừa sau JSON document"
                );
            }

            return new Summary(
                schemaVersion,
                scanned,
                selected,
                total
            );
        }
    }
```

**Thứ tự root fields:** có thể đọc `events` trước `schemaVersion`. Hàm chỉ công bố `Summary` sau khi toàn bộ tài liệu hoàn tất và version hợp lệ; không thực hiện I/O side effect trong lúc tính.

**Overflow:** `Math.addExact` ném `ArithmeticException` nếu bộ đếm/tổng vượt miền `long`. Đây là lỗi có chủ đích, không phải kết quả số sai. Một ứng dụng có thể bắt và chuyển thành mã lỗi miền `TOTAL_OVERFLOW` ở boundary. Không được “nuốt lỗi rồi trả tổng phần trước”.

**Input ownership:** ví dụ quy ước hàm sở hữu `InputStream`; khi parser đóng, source được đóng theo cấu hình auto-close mặc định tương ứng. Trong API production nếu caller cần giữ stream mở, phải đổi/ghi rõ lifecycle contract; không phụ thuộc hành vi không được tài liệu hóa của một wrapper.

### 7.4. Chạy thử kết quả, dữ liệu sai và phần tử không được dùng

```java
    public static void main(String[] args)
        throws Exception {
        String json = """
            {
              "events": [
                {
                  "type":"purchase",
                  "country":"VN",
                  "amountCents":12500,
                  "customer":{"name":"A",
                    "nested":{"xs":[1,2,3]}}
                },
                {
                  "type":"purchase",
                  "country":"US",
                  "amountCents":9000
                },
                {
                  "type":"view",
                  "country":"VN",
                  "extra":{"unknown":[true,false]}
                },
                {
                  "type":"purchase",
                  "country":"VN",
                  "amountCents":7500
                }
              ],
              "schemaVersion":1
            }
            """;

        Summary s = aggregate(
            new ByteArrayInputStream(
                json.getBytes(StandardCharsets.UTF_8)
            )
        );

        if (s.scannedEvents() != 4
            || s.selectedPurchases() != 2
            || s.totalAmountCents() != 20_000) {
            throw new AssertionError(
                "Kết quả projection không đúng: " + s
            );
        }

        String broken = """
            {"schemaVersion":1,"events":[
              {"type":"purchase","country":"VN",
               "amountCents":"12500"}]}
            """;

        try {
            aggregate(new ByteArrayInputStream(
                broken.getBytes(StandardCharsets.UTF_8)
            ));
            throw new AssertionError(
                "Phải từ chối amountCents dạng string"
            );
        } catch (IOException expected) {
            // Test type validation.
        }

        System.out.println("Projection example: PASS");
    }
}
```

Vì bài không chạy compiler/build, lệnh sau chỉ để **người học tự thử** với dự án đã khai báo Jackson Core phù hợp:

```text
1. Tạo file StreamingSalesProjection.java.
2. Ghép bốn đoạn 7.1–7.4 theo thứ tự.
3. Thêm dependency jackson-core có StreamReadConstraints.
4. Biên dịch bằng JDK 17+ và chạy main.
5. Tạo thêm input có JSON bị cắt, field lặp, amount vượt long.
```

### 7.5. Đọc về bộ nhớ: một record, không phải một triệu record

Từ ví dụ:

- Mỗi vòng đọc **một** `ProjectedEvent`.
- Không có `List<ProjectedEvent>` hoặc `List<JsonNode>` theo kích thước toàn input.
- `Summary` chỉ có vài số.
- Các field không dùng không tạo domain DTO, nhưng parser vẫn tiêu thụ bytes và token stream.
- Bộ nhớ vẫn phụ thuộc parser buffers, độ sâu, giới hạn token và bất kỳ tầng buffering trước đó.

Nếu thêm `List<String> allEventIds`, bộ nhớ sẽ tăng theo N; đây là **một thay đổi thuật toán**, không phải lỗi của Jackson.

### 7.6. Khi nào code cần khác đi?

- Cần **trả kết quả theo country**: thêm map accumulator theo quốc gia, rồi giới hạn cardinality.
- Cần **tìm top-k**: dùng heap kích thước k và chính sách tie-break.
- Cần **deduplicate eventId**: đọc eventId và dùng state/chỉ mục bền vững; không thể skip ID.
- Cần **validate đủ tất cả field**: dùng parser validation/schema hoặc parse đầy đủ các trường bắt buộc.
- Cần **truy xuất một record theo ID**: streaming tuần tự có thể phải đọc nhiều record; cân nhắc index/offset, database hoặc format có random access.
- Cần **công bố incremental results**: xác định transaction, retry, checkpoint và cách xử lý input lỗi ở cuối.

## 8. Giới hạn không được bỏ quên: mỗi event có thể lớn bất thường

Một triển khai chỉ giữ một record vẫn có thể tiêu tốn nhiều RAM nếu record chứa chuỗi khổng lồ hoặc array lồng nhau rất sâu.

### 8.1. Phân biệt ba giới hạn

| Loại giới hạn | Ví dụ | Bảo vệ điều gì |
|---|---|---|
| **Tổng input bytes** | 500 MB mỗi request (ví dụ policy) | Tránh dữ liệu vô hạn/DoS đường request |
| **Token hoặc depth** | Max string 16 Ki chars; nesting depth 48 | Tránh token/stack quá lớn |
| **Số record/độ dài một record** | 100k events/request; 256 KiB/row | Tránh vòng lặp và object quá lớn |
| **Thời gian** | Deadline request; max CPU time | Tránh parser bị giữ tài nguyên lâu |
| **Concurrency** | 10 request giải mã đồng thời | Tránh nhiều pipeline cùng tiêu thụ heap |
| **Output cardinality** | Top 100, tối đa 1000 keys | Giới hạn accumulator |

Các số chỉ để minh họa chính sách, **không phải mặc định chuẩn**. Đặt limit theo môi trường và yêu cầu nghiệp vụ.

### 8.2. Tránh dùng `available()` làm kích thước input

Với `InputStream` Java, `available()` không phải tổng kích thước file/network còn lại; nó biểu thị ước lượng số bytes đọc không bị block trong ngữ cảnh API. Không dùng để quyết định “body nhỏ, an toàn”.

Thay vào đó, dùng:

- Giới hạn Content-Length nếu tin cậy ở gateway **kết hợp** đếm bytes thật.
- Một bounded/counting input wrapper.
- Giới hạn số record, kích thước dòng và buffer.
- Deadline/cancellation trong tầng đọc.
- Quota theo tenant/request và concurrency.

### 8.3. Một field bỏ qua vẫn có thể đòi công việc CPU lớn

Nếu unknown field chứa một array với hàng triệu số nhỏ, `skipChildren()` phải tiến qua cấu trúc để xác định nơi nó kết thúc. Không materialize cả array **giảm heap**, nhưng parser không được phép “nhảy qua dấu ngoặc” mà không hiểu cú pháp và escapes.

Vì thế **selective decoding có thể không giảm CPU tỷ lệ thuận với số field đã bỏ qua** trên JSON. Với layout binary/columnar có offset, bức tranh khác.

## 9. NDJSON: streaming theo record mà không giữ cả tệp

Khi mỗi event là một JSON object riêng trên một dòng, có thể xử lý từng record độc lập:

```text
{"type":"purchase","country":"VN","amountCents":12500}
{"type":"purchase","country":"US","amountCents":9000}
{"type":"view","country":"VN","metadata":{"tags":["x"]}}
{"type":"purchase","country":"VN","amountCents":7500}
```

Một pipeline NDJSON thường có cấu trúc:

```mermaid
flowchart LR
    A["File/socket NDJSON"] --> B["UTF-8 decoder"]
    B --> C["Đọc một dòng có giới hạn"]
    C --> D["Parse một JSON object"]
    D --> E["Field projection + validation"]
    E --> F["Accumulator / bounded sink"]
    F --> G["Lặp đến EOF"]
```

Nếu chỉ giữ một dòng, memory theo kích thước **dòng lớn nhất**, không theo tổng số dòng. Nhưng đó chỉ là bảo đảm tốt khi **có giới hạn độ dài dòng**.

### 9.1. `BufferedReader.readLine()` không tự giới hạn record

Một lời gọi:

```java
String line = reader.readLine();
```

đọc đến newline hoặc EOF. Nếu phía gửi tạo một dòng dài 200 MB, bộ nhớ cho `String`/buffer vẫn có thể rất lớn. `readLine()` không nhận đối số `maxLineBytes`.

**Không đồng nghĩa “đọc một dòng = RAM nhỏ”.** Cần giới hạn kích thước record, bytes và mức đồng thời.

### 9.2. Ví dụ đọc dòng có giới hạn ký tự

Code Java dưới đây đọc từng dòng thành một String không dài quá `maxChars` ký tự UTF-16 code units. Nó minh họa **bounded line size**, không phải tối ưu hiệu năng đọc từng ký tự.

```java
import java.io.BufferedReader;
import java.io.IOException;

public final class BoundedLines {
    private BoundedLines() {}

    public static String nextLine(
        BufferedReader reader,
        int maxChars
    ) throws IOException {
        if (maxChars <= 0) {
            throw new IllegalArgumentException(
                "maxChars phải > 0"
            );
        }

        StringBuilder line = new StringBuilder();
        boolean seenAny = false;

        while (true) {
            int ch = reader.read();
            if (ch == -1) {
                if (!seenAny) return null;
                return checkedLine(line.toString(), maxChars);
            }

            seenAny = true;
            if (ch == '\n') {
                return checkedLine(line.toString(), maxChars);
            }

            line.append((char) ch);
            if (line.length() > maxChars + 1L) {
                throw new IOException("Dòng quá dài");
            }
        }
    }

    private static String checkedLine(
        String raw,
        int maxChars
    ) throws IOException {
        String value = raw.endsWith("\r")
            ? raw.substring(0, raw.length() - 1)
            : raw;

        if (value.length() > maxChars) {
            throw new IOException("Dòng quá dài");
        }
        return value;
    }
}
```

Ở đây allowance `maxChars + 1` dành cho ký tự `\r` trước `\n` trong dạng CRLF. Hàm `checkedLine(...)` sau đó bảo đảm nội dung trả về **không vượt maxChars**, kể cả dòng cuối kết thúc bằng EOF. Một implementation production nên thiết kế ranh giới theo **bytes hoặc characters rõ ràng**, không trộn cả hai.

### 9.3. Lưu ý về UTF-8 và ký tự được biểu diễn bằng nhiều code unit

Một ký tự có thể dùng nhiều byte UTF-8; trong Java `String.length()` đo số **UTF-16 code units**, không phải số byte UTF-8 hay số Unicode code points.

Nếu hệ thống giới hạn một request tối đa 64 KiB, `maxChars=65536` **không bảo đảm** body tối đa 64 KiB. Cần thêm byte-counting stream ở đầu vào.

### 9.4. Dùng decoder chặt với malformed UTF-8

Ví dụ tạo `Reader` phát lỗi trên input UTF-8 sai thay vì chấp nhận ký tự thay thế không mong muốn:

```java
import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static BufferedReader strictUtf8Reader(InputStream in) {
    var decoder = StandardCharsets.UTF_8
        .newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

    return new BufferedReader(
        new InputStreamReader(in, decoder)
    );
}
```

Đây là hàm trợ giúp có thể đặt trong một utility class cùng imports tương ứng. Khi thực hiện streaming qua `InputStreamReader`, decoder duy trì trạng thái của chuỗi byte UTF-8 giữa các lần read; không được tự giải mã mỗi network chunk độc lập rồi ghép string nếu một ký tự có thể bị cắt ngang.

### 9.5. Từ một dòng đến một event projection

Với NDJSON, có hai lựa chọn:

1. Dùng parser trên String của mỗi dòng rồi chỉ đọc những field quan tâm.
2. Dùng API parser incremental/non-blocking có khả năng nhận bytes và phát token theo stream, cùng giới hạn record.

Phương án 1 thường dễ viết và debug hơn; nó vẫn phải cấp phát **String của dòng**, nên memory theo record size. Phương án 2 có thể giảm copy, nhưng quản lý framing, buffer và lifetime phức tạp hơn.

**Giới hạn hợp đồng:** nếu NDJSON cho phép mỗi dòng chỉ là một JSON object, cần xác minh parser đã đọc hết **chính dòng đó** và không còn token thừa. Bỏ qua kiểm tra cuối dòng có thể làm parser chấp nhận `{}{}` như một dòng chứa hai JSON values tùy cách API đọc.

### 9.6. Blank line, line number và partial failure

Một pipeline cần quyết định:

- Dòng trống được **bỏ qua** hay là lỗi format?
- Dòng cuối không có newline có hợp lệ không? NDJSON thường cho phép.
- Nếu dòng thứ 250.000 lỗi, trả lỗi có line number nào?
- Nếu đã commit 249.999 dòng, có rollback được không?
- Khi retry từ dòng lỗi, làm sao tránh xử lý trùng?
- Nếu đọc qua HTTP chunked transport, chunk boundary **không phải** line boundary.

Nếu business contract đòi all-or-nothing cho cả file, xử lý từng dòng rồi ghi DB ngay **không đủ**. Dùng staging/transaction hoặc thiết kế atomic publish sau kiểm tra toàn stream.

## 10. CSV: chỉ giữ ba cột, nhưng phải tôn trọng quoting

Một CSV có header:

```csv
orderId,status,country,amountCents,customerComment
o-1,paid,VN,12500,"Sản phẩm, giao nhanh"
o-2,paid,US,9000,"Gửi sau"
o-3,cancelled,VN,7500,"Không thu tiền"
```

Để tính tổng đơn trả tiền ở VN, cần các cột `status`, `country`, `amountCents`. Ta có thể chỉ giữ ba giá trị này trong accumulator và không tạo object chứa tất cả các cột.

### 10.1. Vì sao `String.split(",")` thường sai?

Một CSV hợp lệ có dấu phẩy trong quoted field:

```csv
"Sản phẩm, giao nhanh",VN,12500
```

Nếu `split(",")`, ta tạo ra số cột sai. Trường CSV còn có thể chứa newline, dấu ngoặc kép escape, và các quy tắc header khác nhau.

**Dùng một parser CSV có hợp đồng escaping/quoting phù hợp**, không tự tách cột bằng dấu phẩy trừ khi **nguồn dữ liệu có format rất hạn chế được công bố rõ**.

### 10.2. Mẫu duyệt từng CSV record và chỉ đọc cột cần

Ví dụ minh họa với Apache Commons CSV, yêu cầu dependency của thư viện và phiên bản API tương ứng:

```java
import org.apache.commons.csv.CSVFormat;
import org.apache.commons.csv.CSVParser;
import org.apache.commons.csv.CSVRecord;

import java.io.Reader;

static long sumPaidVn(Reader reader) throws Exception {
    long sum = 0;

    CSVFormat format = CSVFormat.DEFAULT.builder()
        .setHeader()
        .setSkipHeaderRecord(true)
        .build();

    try (CSVParser csv = format.parse(reader)) {
        for (CSVRecord row : csv) {
            String status = row.get("status");
            String country = row.get("country");

            if (!"paid".equals(status) ||
                !"VN".equals(country)) {
                continue;
            }

            long amount = Long.parseLong(
                row.get("amountCents")
            );
            if (amount < 0) {
                throw new IllegalArgumentException(
                    "amountCents âm ở CSV record"
                );
            }

            sum = Math.addExact(sum, amount);
        }
    }

    return sum;
}
```

**Quan trọng:** đoạn code minh họa cách chiếu cột trong vòng xử lý; nó **chưa có toàn bộ validation** như kiểm tra duplicate header, record length, dữ liệu thiếu, miền giá trị hoặc record rất dài. Một parser CSV thường vẫn cần **tokenize** những cột bị bỏ qua để tìm ranh giới. Vì vậy “chỉ đọc ba cột bằng getter” không đồng nghĩa parser không có chi phí decode/allocate cho những cột khác.

### 10.3. Header-to-index mapping chỉ cần dựng một lần

Nếu dùng parser hỗ trợ truy cập theo index, ta có thể:

1. Đọc header và xác định `statusIndex`, `countryIndex`, `amountIndex`.
2. Validate header không thiếu/trùng.
3. Với từng record, chỉ chuyển đổi giá trị ở những vị trí đó.
4. Giới hạn độ dài record/cột và báo lỗi có line/record number.

Đây là ví dụ **chuyển dữ liệu động ở boundary thành một hợp đồng tĩnh**. Trong core nên dùng tên cột typed/schema thay vì xử lý key string tuỳ ý ở mọi điểm nóng.

### 10.4. Khi nào CSV không phù hợp?

Nếu dữ liệu có trường nested phức tạp, binary payload, schema evolution nhiều phiên bản hoặc cần random access theo cột, CSV thường phải parse lại toàn file và không tự cung cấp index/typed schema. Hãy chọn format theo workload, không cố gắng dùng CSV cho mọi hệ thống chỉ vì dễ xem bằng text editor.

## 11. Binary TLV: trường có length nên có thể bỏ qua payload

Một định dạng *Type–Length–Value (TLV)* có cấu trúc:

```text
record:
  fieldTag:   1 byte (ví dụ)
  length:     4 byte unsigned (ví dụ)
  payload:    length bytes

record = (tag,length,payload)*
```

Nếu ứng dụng chỉ cần tag 1, 3 và 8, có thể skip payload của những tag khác dựa trên **length** sau khi kiểm tra hợp lệ.

### 11.1. Nguyên tắc an toàn của length-prefixed field

Với một buffer dài \(B\), parser đang ở offset \(o\) và field khai báo độ dài \(L\). Điều kiện:

\[
0 \le o \le B,\qquad
0 \le L \le B-o.
\]

**Không** chỉ kiểm tra `o+L <= B` khi `o+L` có thể overflow kiểu integer.

Một đoạn pseudo-code:

```text
while cursor < recordEnd:
    tag = readTag()
    length = readLengthChecked()
    if length > recordEnd - cursor:
        reject truncated/malicious field

    if tag in neededFields:
        decodeFromBoundedSlice(cursor, length)
    else:
        skipExactly(length)

    cursor += length
```

`skipExactly` phải kiểm tra stream thực sự tiến được đủ `length` bytes; một lời gọi `InputStream.skip(n)` của Java **không được giả định luôn skip đủ n bytes**, vì nó có thể trả số bytes skip ít hơn. Cần loop và kiểm tra EOF/zero progress phù hợp, hoặc dùng API skip đầy đủ với xử lý lỗi.

### 11.2. Cách làm sai: bỏ qua length mà không kiểm tra

```text
length = read32()
cursor += length       // Không kiểm tra overflow, recordEnd, EOF.
```

Một input độc hại có thể làm cursor vượt buffer, đổi dấu, skip qua record tiếp theo hoặc khiến parser cho rằng toàn bộ dữ liệu hợp lệ. **Selective decoding không làm giảm yêu cầu kiểm tra framing**.

### 11.3. TLV không tự có schema

Tag 5 có thể là nhiệt độ float32, số đo int64 hoặc chuỗi UTF-8. Schema phải quy định:

- Type của field.
- Đơn vị/encoding/endianness.
- Lặp field, bắt buộc/tuỳ chọn.
- Version compatibility.
- Giới hạn length.
- Thứ tự và duplicate handling.

Nếu đổi ý nghĩa tag mà không đổi schema version hoặc field number, reader cũ có thể trả giá trị sai rất khó phát hiện.

## 12. Protocol Buffers: unknown fields và wire types

Protocol Buffers là ví dụ của một định dạng nhị phân có **field number và wire type**. Một parser có thể nhận biết ranh giới những field không dùng để skip, tùy wire type.

Ví dụ message:

```proto
syntax = "proto3";

message Event {
  string event_id = 1;
  string type = 2;
  string country = 3;
  int64 amount_cents = 4;
  bytes diagnostics = 5;
}
```

### 12.1. Điều gì có thể tận dụng?

- Field không dùng có thể được skip theo wire type/length trong một parser thích hợp.
- Reader dùng generated types có schema rõ giúp kiểm tra kiểu ở boundary.
- Một định dạng nhị phân có thể giảm overhead so với JSON text trong một số workload.
- Nếu input đã được chunk theo message, có thể xử lý một message rồi giải phóng reference.

### 12.2. Không nhầm “Protobuf hỗ trợ unknown fields” với “tự động projection”

Nhiều API generated parser sẽ **parse cả message** và tạo object chứa những field được biết trong schema; có thể giữ unknown fields tùy runtime/phiên bản. Để chỉ đọc vài field mà không materialize message đầy đủ, cần một **streaming/low-level reader** hoặc thiết kế schema/thư viện phù hợp.

Những chi tiết cần phân biệt:

- Một field `string`/`bytes` là length-delimited nhưng parser vẫn phải kiểm tra length.
- Một wire value dạng varint phải được đọc để biết nó kết thúc ở đâu.
- Field lặp và packed repeated có semantics khác một scalar.
- Proto3 có những quy tắc presence/default cụ thể; **missing** và **giá trị mặc định** không thể phân biệt tự động cho mọi scalar field nếu schema không hỗ trợ presence như cần thiết.
- Dữ liệu không tin cậy phải bị giới hạn recursion depth, message size và bytes.
- Chỉ skip field chưa đủ để xác minh business invariants của field ấy.

### 12.3. Dùng field number có kỷ luật

Khi evolution schema:

- Không tái sử dụng field number đã dùng cho ý nghĩa khác.
- Không giả định đổi kiểu dây (wire type) luôn tương thích.
- Giữ hướng dẫn migration cho client cũ.
- Định nghĩa required-at-business-level dù format có default values.
- Cân nhắc `optional` presence cho những field cần phân biệt missing với giá trị mặc định.

Projection là khả năng của **đường đọc có schema**; nó không cho phép bỏ qua quản lý schema.

## 13. Avro, Parquet, Arrow: projection nào thực sự giảm I/O?

Có ba mô hình quan trọng:

1. **Row-oriented:** dữ liệu theo record; dễ đọc cả record, nhưng chọn vài cột có thể vẫn phải đi qua bytes của các trường khác.
2. **Column-oriented storage:** các giá trị của cùng cột nằm gần nhau hoặc trong page riêng; đọc ít cột có thể giảm bytes I/O và giải nén.
3. **Columnar in-memory:** dữ liệu nhiều cột gần nhau theo buffer typed; có lợi cho vectorized scan nhưng không tự cải thiện I/O nếu file nguồn vẫn dạng row text.

### 13.1. Avro và reader schema

Avro có schema mô tả field/order và cơ chế schema resolution. Một reader có thể chọn schema chỉ yêu cầu những field cần đọc khi **writer/reader schema tương thích**, đồng thời dùng thư viện hỗ trợ skip dữ liệu không cần.

Nhưng không nên nhầm:

- Avro object container file có block framing/compression.
- Binary record values được encode theo writer schema, **không phải mọi field đều có tag + length như TLV**.
- Để skip một field, reader cần biết cách đọc/skip theo **schema của field**.
- Nếu block nén chung chứa nhiều record/field, vẫn có thể phải giải nén block dù chỉ lấy một vài field.

Khả năng projection và tiết kiệm I/O phụ thuộc implementation, compression và layout thực tế.

### 13.2. Parquet và đọc ít cột

Một file Parquet thường lưu các **column chunks** trong row groups, có metadata/statistics và page encoding. Nếu truy vấn chỉ cần `country` và `amountCents`, reader có thể không phải đọc payload column chunks của `customerNote` hoặc những cột lạnh khác khi format/reader hỗ trợ projection.

```text
Row group 1:
  country column chunks
  amountCents column chunks
  customerNote column chunks

Query chỉ đọc:
  country
  amountCents

Nếu reader đẩy projection xuống storage:
  không cần load/decode customerNote column chunks.
```

Đây là dạng selective decoding có thể tiết kiệm **I/O bytes thực**, không chỉ object allocations. Nhưng nếu các cột đã được gom/nén theo cách khác, savings phụ thuộc reader, page và cache.

### 13.3. Projection pushdown khác predicate pushdown

- **Projection pushdown:** chỉ đọc/giải mã những **cột** được yêu cầu.
- **Predicate pushdown:** đưa điều kiện lọc tới gần nguồn/reader, có thể loại hàng, page hoặc row group sớm nếu metadata/statistics hỗ trợ.
- **Partition pruning:** không đọc những partition không phù hợp filter.
- **Row-group/page pruning:** bỏ phần dữ liệu khi thống kê chứng minh không thể có kết quả.

Ví dụ:

```sql
SELECT country, amount_cents
FROM events
WHERE event_type = 'purchase'
  AND country = 'VN';
```

Điều kiện và projection phải đảm bảo **đọc đủ những cột cần để lọc**. Nếu chọn output chỉ có `amount_cents` nhưng filter theo `event_type` và `country`, engine vẫn cần thông tin về hai cột filter (hoặc metadata tương đương) để quyết định.

### 13.4. Thống kê là cơ hội bỏ qua, không thay thế điều kiện đúng

Nếu row group có `amountCents` min 100, max 500 và filter `amountCents > 1000`, metadata có thể giúp bỏ row group. Nhưng chỉ khi thống kê đáng tin và ngữ nghĩa so sánh/NULL phù hợp.

Không được bỏ qua xử lý những row không được prune chỉ vì row-group statistics trông có vẻ gần đúng. Với dữ liệu lỗi, NaN, null và version khác, cần tuân theo semantics của format/query engine.

### 13.5. Arrow chủ yếu là biểu diễn cột trong bộ nhớ

Apache Arrow là một hệ thống đặc tả định dạng cột trong memory và giao thức IPC/tiện ích liên quan. Nó hữu ích cho truyền/đọc batch typed, giảm object materialization trong vài pipeline. Nhưng một mảng Arrow **không tự làm mọi truy vấn nhanh**, và không phải lời bảo đảm rằng không có copy ở mọi bước.

Muốn có *zero-copy* hoặc vectorized scan an toàn cần:

- Buffer alignment và offset đúng.
- Bitmap validity/null semantics.
- Lifetime và ownership.
- Kích thước logic và physical capacity.
- Endianness/encoding/cross-language compatibility.
- Đường giao tiếp có thực sự chia sẻ/copy buffer hay không.

## 14. Schema evolution: chọn ít field vẫn phải hiểu phiên bản

### 14.1. Trường mới không dùng

Một producer thêm `deviceFirmware` vào event. Nếu đó là field tùy chọn không ảnh hưởng luật tính tổng, reader cũ có thể bỏ qua theo **forward-compatibility policy**.

Nhưng bỏ field mới không thể an toàn nếu field đó thay đổi **ý nghĩa** của các trường cũ. Ví dụ producer thêm `currency` và từ nay `amount` có thể là nhiều loại tiền. Reader cũ vẫn cộng tất cả như cent của cùng currency sẽ sai.

### 14.2. Field cũ đổi tên hoặc đổi type

- `amountCents` thành `amount` float64: typed reader cũ có thể không hiểu; cần version/adapter.
- `country` thành numeric country ID: phải có mapping/version.
- `type` tách thành `eventType`: có thể cần hỗ trợ cả hai phiên bản trong thời kỳ migration.
- `eventId` từ optional thành bắt buộc để dedupe: projection phải cập nhật; không thể tiếp tục skip ID.

**Schema evolution là biến đổi hợp đồng**, không phải một tùy chọn parser có thể bật để tự giải quyết.

### 14.3. Không nên dùng `getValueAs...` để “tương thích mọi loại”

Coercion tự động từ String sang Number có thể giúp migration tạm thời, nhưng cũng có thể che input lỗi, mất precision hoặc biến null thành zero. Nếu phải chấp nhận nhiều schema, hãy:

1. Đọc `schemaVersion`.
2. Chọn decoder tương ứng cho phiên bản đó.
3. Chuyển sang **canonical typed model**.
4. Validate invariant.
5. Chỉ sau đó mới tính toán hoặc công bố.

Một decoder versioned có thể có nhiều nhánh nội bộ nhưng **API typed phía sau vẫn ổn định**.

## 15. UTF-8, chunk boundaries và parse incremental thực sự

### 15.1. Ví dụ một ký tự bị chia giữa chunks

Ký tự € được encode bằng các byte UTF-8:

```text
UTF-8 bytes cho €: E2 82 AC

Chunk A: E2 82
Chunk B: AC
```

Nếu làm:

```text
textA = decodeUtf8(chunkA)
textB = decodeUtf8(chunkB)
text = textA + textB
```

với decoder **không giữ trạng thái giữa các chunk**, có thể nhận ký tự thay thế hoặc lỗi, dù chuỗi bytes gốc hoàn toàn hợp lệ.

Dùng `CharsetDecoder`/`InputStreamReader` hoặc parser bytes có hỗ trợ incremental decoding đúng cách. Nếu dùng non-blocking JSON parser, phải tuân thủ API nạp buffer và trạng thái “need more input” của parser.

### 15.2. JSON escape có thể bị chia qua chunks

```text
Chunk A: {"text":"abc\\u
Chunk B: 0041def"}
```

Đây là mô tả ký tự trong một **chuỗi bytes bị chia**, không phải hai tài liệu JSON. Parser phải ghi nhớ nó đang đọc JSON escape và ghép thành ký tự hợp lệ theo syntax.

Không dùng `String.split("}{")`, `indexOf('}')` hoặc tìm newline thô cho một JSON document bất kỳ để xác định record.

### 15.3. Framing phải rõ

Một stream TCP chỉ là **chuỗi bytes**, không bảo đảm mỗi lần `read` trả đúng một message. Một HTTP chunk cũng không bảo đảm đúng một record. Nếu cần phân biệt các message:

- Dùng length prefix có kiểm tra.
- Dùng NDJSON nếu mỗi JSON value ở một dòng và strings được escape đúng.
- Dùng container format có framing.
- Dùng parser JSON duy trì state để đọc một document hoàn chỉnh.

**Không nhầm ranh giới network chunk với ranh giới dữ liệu nghiệp vụ.**

### 15.4. UTF-8 strictness và canonicalization

Khi xử lý ID, chữ Unicode có thể có nhiều cách biểu diễn tương đương về mặt hiển thị. Một parser UTF-8 hợp lệ không tự chuẩn hóa Unicode theo policy ID.

Nếu ID dùng để dedupe, kiểm tra quyền hoặc join database, phải xác định:

- Canonical encoding và normalization.
- Có phân biệt chữ hoa/thường không.
- Cho phép những ký tự Unicode nào.
- Có trim whitespace không.
- Bản ghi nào là duplicate sau canonicalization.

Không thực hiện normalization khác nhau ở hai tầng rồi hy vọng `Set<String>` giải quyết nhất quán.

## 16. Backpressure: consumer không được để producer tạo buffer vô hạn

Giảm bộ nhớ parser là chưa đủ nếu pipeline tạo một hàng đợi vô hạn giữa network và consumer.

```text
Producer: 50.000 records/s
                  |
                  v
              Unbounded queue
                  |
Consumer: 20.000 records/s

Backlog tăng 30.000 records/s.
Sau 60 giây: thêm khoảng 1.800.000 records chờ.
```

Bất kể parser mỗi record chỉ dùng ít RAM, **hàng đợi record đã parse** vẫn tăng theo số record tồn đọng.

### 16.1. Giới hạn bộ nhớ ở cấp pipeline

Tổng bộ nhớ làm việc có thể gần:

\[
M \approx M_\text{decoder}
+ M_\text{queue}
+ M_\text{active workers}
+ M_\text{aggregator}
+ M_\text{output}.
\]

Nếu mỗi record được giữ trong queue là 2 KiB và backlog 1.800.000, riêng payload danh nghĩa đã khoảng 3,6 GB, chưa kể object overhead/GC. **Không gọi pipeline là bounded-memory chỉ vì JSON parser chạy streaming**.

Một pipeline nên có:

- Queue capacity theo record và/hoặc bytes.
- Giới hạn số in-flight requests/batches.
- Chính sách khi queue đầy: dừng đọc, backpressure, retry hoặc từ chối.
- Deadline/cancellation và cleanup resource.
- Metric queue depth/bytes/age.
- Giới hạn trạng thái aggregate theo số key.

### 16.2. Batch có giới hạn là cầu nối giữa streaming và SIMD

Ta có thể gom tối đa \(B\) projection vào một buffer:

```mermaid
flowchart LR
    S["Source bytes"] --> P["Incremental parser"]
    P --> Q["Bounded batch<br/>tối đa B rows"]
    Q --> T["Pure transform<br/>vector/chunk nếu có ích"]
    T --> A["Small accumulator"]
    A --> O["Committed result"]
```

Ưu điểm: tránh một object cho toàn dataset, nhưng vẫn có dữ liệu đủ lớn để quét cột hoặc SIMD theo lô. Đánh đổi: tăng latency cho record đầu, thêm buffer \(O(B)\) và yêu cầu xử lý phần dư của batch khi chưa đủ \(B\).

Không chọn \(B\) chỉ vì “CPU thích 1024 phần tử”; cần đo theo throughput, bandwidth, queue wait, deadline và semantics của use case.

### 16.3. Streaming với Reactor/Flow không miễn trừ tài nguyên

Trong Java có thể xây pipeline theo `Flow.Publisher`/`Subscriber` hoặc thư viện reactive tương tự. Tín hiệu demand có thể giúp consumer điều tiết số phần tử được gửi, **nếu nguồn và các operator tuân thủ giao thức backpressure**.

Nếu source đã tải toàn bộ 5 GB vào `byte[]` trước khi phát các phần, việc dùng publisher không khôi phục được lợi ích streaming ở tầng I/O.

Nếu operator `buffer`/`groupBy` có state không giới hạn, backpressure ở đầu luồng cũng chưa đủ.

### 16.4. Producer chậm không làm parser tự động đúng

Network có thể bị chậm, tạm dừng hoặc ngắt giữa một token. Pipeline phải:

- Giữ parser state qua các lần đọc.
- Không công bố record chưa hoàn chỉnh.
- Có timeout/deadline.
- Phát hiện EOF bất thường.
- Đóng input khi cancel.
- Phân biệt lỗi mạng với lỗi schema/syntax.

Không dùng “socket đóng” như tín hiệu duy nhất rằng record cuối đã hợp lệ nếu format đòi length, checksum hoặc explicit end-of-document.

## 17. Lỗi và commit: đọc từng phần không có nghĩa commit từng phần

Nếu một file có một triệu sự kiện và record cuối bị hỏng, parser streaming có thể đã tính được tổng cho 999.999 record trước đó. **Có được trả tổng đó không?** Tùy hợp đồng.

### 17.1. Ba chính sách thường gặp

| Chính sách | Hành vi | Yêu cầu |
|---|---|---|
| **All-or-nothing** | Có lỗi ở đâu → không công bố kết quả | Staging hoặc accumulator chưa commit; validation toàn nguồn |
| **Partial success có báo cáo** | Trả kết quả phần tốt + lỗi theo record | Định nghĩa rõ `processed/skipped/failed`, cursor và retry |
| **At-least-once streaming** | Commit từng record/chunk có thể retry | Idempotency, offset/checkpoint và duplicate handling |

Một hàm `aggregate(InputStream)` chỉ trả một `Summary` sau EOF như ví dụ mục 7 phù hợp với **không công bố kết quả nửa chừng**. Nhưng nó không tự bảo đảm toàn bộ đầu vào đã được **lưu bền vững** hoặc có thể rollback tác động ngoài process.

### 17.2. Checkpoint đúng ranh giới dữ liệu

Trong NDJSON, checkpoint có thể dựa trên:

- Offset byte sau **record hoàn chỉnh**.
- ID message/partition/offset của queue.
- Checkpoint nội bộ của container format.
- Batch ID, schemaVersion và phiên bản nguồn.

Không checkpoint giữa một UTF-8 code point, JSON escape hoặc khi parser còn đang ở giữa object nếu cơ chế resume không hỗ trợ trạng thái đó.

Nếu input được gzip nguyên file, một offset ở **decompressed text** không nhất thiết tương đương vị trí có thể seek vào compressed file. Cần format/index hỗ trợ resume hoặc replay từ checkpoint hợp lệ.

### 17.3. Exactly-once không xuất hiện từ `skipChildren()`

Một stream nhận lặp hai event có cùng `eventId` sẽ tính hai lần nếu không có deduplication. Vì vậy khi chuyển từ full parse sang projection:

- Nếu trước đây code dùng `eventId` để dedupe, nó **vẫn là field cần dùng**, dù không xuất hiện trong công thức tổng.
- Nếu cần ngăn double charge, dùng transaction/idempotency key ở bước commit.
- Nếu event có tenant, ID có thể cần namespace bởi tenant để tránh trùng hoặc lộ dữ liệu.
- Việc ACK nguồn sau commit và retry sau crash có thể tạo duplicate; cần policy cụ thể.

**Tập field cần đọc là toàn bộ field cần cho *tính đúng của quy trình*, không chỉ cho phép toán ở một dòng code.**

### 17.4. Không “bỏ qua lỗi” bằng catch-all

```java
// Phản ví dụ:
try {
    processOneRecord();
} catch (Exception ignored) {
    // Tiếp tục như không có gì xảy ra.
}
```

Cách này dễ che:

- JSON sai cú pháp hoặc bị cắt.
- Token số vượt long.
- Vi phạm schema.
- Lỗi I/O, file bị rút, socket timeout.
- Vi phạm quyền tenant.
- Lỗi logic/bug trong phép tính.

Nếu chính sách cho phép bỏ record lỗi, phải **phân loại lỗi**, xác định record boundary an toàn và ghi metric/audit có giới hạn. Với một JSON document chứa mảng lớn, không thể giả định sau mọi syntax error parser có thể nhảy tới object tiếp theo một cách chính xác.

## 18. Validation và an toàn: chỉ giải mã ít field không làm input an toàn hơn

Một nguyên tắc dễ hiểu nhầm:

> “Chúng ta không sử dụng trường `customer` nên không cần quan tâm dữ liệu trong đó.”

Đúng một phần: không cần dựng domain object cho customer nếu phép tính không dùng. Nhưng parser vẫn phải bảo vệ **cấu trúc, giới hạn, encoding, quyền và hành vi của dữ liệu không tin cậy**.

### 18.1. Các nhóm input xấu cần kiểm thử

| Tình huống | Nguy cơ | Cách xử lý |
|---|---|---|
| JSON quá lớn | Tốn I/O, CPU, thời gian | Max bytes/deadline/quota |
| String cực dài | Allocation/GC | Token/string length limit |
| Lồng nhau hàng nghìn cấp | Stack/depth exhaustion | Nesting limit |
| Event array vô hạn | Thời gian/accumulator overflow | Event count/time limit |
| Number cực dài | Parser/precision overflow | Number length và kiểu miền |
| Field trùng `amountCents` | First/last wins khác nhau | Duplicate policy rõ |
| `amountCents="100"` | Coercion che lỗi | Token type check |
| UTF-8 bị cắt | Dữ liệu lỗi encoding | Decoder strict |
| Giá trị null/missing | Lỗi hợp đồng | Presence/nullable policy |
| Quốc gia/timestamp không hợp lệ | Kết quả lọc sai | Typed validation |
| Payload nén mở rộng rất lớn | Decompression bomb | Giới hạn bytes sau giải nén |
| Metadata chứa dữ liệu nhạy cảm | Log/cache leak | Không log raw payload; kiểm soát retention |
| Trường tương lai đổi nghĩa | Sai schema | Version/compatibility policy |

### 18.2. Chặn decompression bomb ở phía sau codec

Nếu input nhận dạng gzip 2 MB nhưng giải nén thành 5 GB, kiểm tra chỉ **compressed body length** là chưa đủ. Cần giới hạn **decompressed bytes** và thời gian parse, phù hợp sức chứa service.

Với JSON nén, pipeline có thể là:

```text
Compressed InputStream
      |
      v
GZIP decoder
      |
      v
Byte-counting limit [decompressed]
      |
      v
JSON streaming parser
```

Tại chỗ nào đặt limiter quyết định nó giới hạn **bytes nào**. Có thể cần kiểm tra cả compressed bytes để tránh quá tải network/storage và decompressed bytes để bảo vệ CPU/RAM.

### 18.3. Không log object nguyên gốc khi chỉ cần projection

Một lợi ích của selective decoding là **giảm nhu cầu giữ dữ liệu riêng tư trong domain object và log**. Nhưng chỉ đúng nếu code không làm:

```java
logger.info("incoming: {}", entireJsonBody);
```

Log toàn bộ body có thể chứa thông tin khách hàng không cần thiết, làm mất lợi ích về data minimization. Nên log:

- Request ID/correlation ID.
- Schema version, record count, selected count.
- Thời gian parse và error code.
- Vị trí lỗi đã được làm sạch (offset/line), không echo giá trị nhạy cảm.
- Metric bytes đã đọc và mức sử dụng tài nguyên.

Từ “không materialize” không đồng nghĩa bytes không tồn tại ở network buffers, proxy logs, object storage hoặc tracing.

### 18.4. Không dùng field projection để bỏ qua authorization

Nếu một event có `tenantId` và luật yêu cầu chỉ đọc dữ liệu của tenant đang gọi, `tenantId` là **field cần thiết cho quyền truy cập**, ngay cả khi phép tổng không dùng ID tenant trong công thức.

Nếu bỏ qua field này rồi cộng tất cả các record, hệ thống có thể tạo dữ liệu cross-tenant. **Tập field cần dùng phải bao gồm những field phục vụ bảo mật và correctness**, không chỉ những trường hiển thị ở output.

## 19. Ví dụ nhị phân Java 17: skip payload không cần mà không cấp phát mảng

Để minh họa khác biệt giữa **parse JSON text** và **skip field có độ dài**, xét một format TLV đơn giản do ta tự định nghĩa cho bài học:

```text
Mỗi field:
  1 byte tag (unsigned)
  4 byte length (signed int, big-endian, bắt buộc >=0)
  length byte payload

Tag 7:
  payload phải đúng 8 byte, chứa signed int64 big-endian
  biểu diễn amountCents không âm.

Các tag còn lại:
  không giải mã, chỉ skip theo length sau khi kiểm tra.
```

Đây là **format minh họa tự thiết kế**, không phải cú pháp chuẩn của Protobuf, Avro hay Parquet.

### 19.1. Code đọc các field cùng một stream

```java
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

public final class TlvProjection {
    private static final int MAX_FIELD_BYTES = 1_048_576;

    private TlvProjection() {}

    public static long sumTag7(InputStream input)
        throws IOException {
        Objects.requireNonNull(input);
        DataInputStream stream = new DataInputStream(input);
        long sum = 0;

        while (true) {
            int tag = stream.read();

            if (tag == -1) {
                // EOF hợp lệ tại ranh giới field.
                return sum;
            }

            // readInt() sẽ ném EOFException nếu header bị cắt.
            int length = stream.readInt();

            if (length < 0 || length > MAX_FIELD_BYTES) {
                throw new IOException(
                    "Length âm hoặc vượt giới hạn"
                );
            }

            if (tag == 7) {
                if (length != Long.BYTES) {
                    throw new IOException(
                        "Tag 7 cần payload đúng 8 byte"
                    );
                }
                long amountCents = stream.readLong();
                if (amountCents < 0) {
                    throw new IOException(
                        "Amount không được âm"
                    );
                }
                sum = Math.addExact(sum, amountCents);
            } else {
                // Java 12+: skip đủ hoặc ném IOException.
                stream.skipNBytes(length);
            }
        }
    }
}
```

Code không tạo `byte[] payload` cho mỗi unknown tag. Nó chỉ sử dụng header, kiểm tra length và yêu cầu stream skip chính xác. **Tuy nhiên**, bỏ qua bytes không đồng nghĩa mọi loại input stream hỗ trợ random seek; `skipNBytes` có thể vẫn phải tiêu thụ bytes để tiến tới phần kế tiếp.

### 19.2. Điều cần gia cố nếu dùng thực tế

- **Tổng số bytes/document** vẫn phải có limit bên ngoài.
- **Record framing:** format hiện tại chỉ có chuỗi field, không khai báo số field hay record CRC.
- **Checksum:** nếu cần phát hiện payload bị sửa, không được skip xác minh checksum theo hợp đồng.
- **Version:** phải có version/magic header hoặc negotiation; đừng đổi ý nghĩa tag 7 âm thầm.
- **Overflow:** `Math.addExact` ném exception khi tổng vượt `long`, cần map sang lỗi miền tại boundary.
- **Ownership:** hàm ví dụ **không đóng** `InputStream`; caller có trách nhiệm đóng. Điều này khác với ví dụ JSON nơi parser sở hữu input.
- **Truncated payload:** `readLong` và `skipNBytes` phát lỗi EOF khi bytes chưa đủ.
- **Invalid tag:** ví dụ cho phép mọi tag ngoài 7; production phải có unknown-field policy.
- **Security:** giới hạn bytes đã giải nén và số field, xác thực dữ liệu nguồn và tenant.

### 19.3. Kiểm thử format tự tạo

Input nhị phân gồm:

```text
tag=1, length=3, payload=[11,22,33]
tag=7, length=8, payload=12500 (int64 big-endian)
tag=2, length=0, payload=[]
tag=7, length=8, payload=7500  (int64 big-endian)
EOF
```

Tổng cần bằng `20.000`. Thử thêm:

- Header bị cắt ở `length`.
- Tag 7 có length 4 hoặc 9.
- Payload ít hơn length.
- Length âm, vượt max.
- Giá trị amount âm.
- Tổng overflow.

Không so tổng đúng đơn độc rồi kết luận format an toàn: cần kiểm tra cả **biên field và lỗi cấu trúc**.

## 20. Đồng thời: một parser thường có trạng thái riêng của một stream

Một parser stateful có token hiện tại, stack cấu trúc, input buffer và vị trí đang đọc. **Không nên để nhiều worker gọi `nextToken()` trên cùng một `JsonParser` mà không có giao thức**.

### 20.1. Một reader, nhiều worker xử lý projection

Một kiến trúc dễ hiểu:

```mermaid
flowchart LR
    A["Reader / Parser<br/>một owner"] --> B["Bounded queue các projection"]
    B --> C1["Worker 1<br/>pure compute"]
    B --> C2["Worker 2<br/>pure compute"]
    B --> C3["Worker ..."]
    C1 --> D["Merge results"]
    C2 --> D
    C3 --> D
    D --> E["Commit"]
```

Điều kiện:

1. Chỉ parser owner tiến qua token của stream.
2. Projection được chuyển giao dưới dạng immutable value hoặc buffer có ownership rõ.
3. Worker xử lý phần việc độc lập.
4. Queue bounded để không giữ vô hạn projection.
5. Kết quả từng worker được hợp nhất đúng, có chính sách ordering/overflow.
6. Giai đoạn commit đảm bảo transaction/idempotency nếu có side effect.

### 20.2. Parallelism không luôn giúp parser-bound job

Nếu bottleneck là **một gzip decompressor** hoặc một JSON parser phải đọc text theo thứ tự, thêm worker tính toán ở phía sau có thể không tăng throughput nếu producer không cấp đủ dữ liệu. Ngược lại, nếu mỗi projection cần phép tính CPU nặng, worker pool theo chunk có thể hữu ích.

**Đo từng stage trước**: I/O, decompress, tokenize, validate/projection, compute, merge và commit.

### 20.3. Chia file theo offset có thể làm hỏng record

Nếu một worker nhận bytes `[0, 1000000)` và worker khác nhận `[1000000, 2000000)`, điểm chia có thể nằm giữa:

- Ký tự UTF-8 nhiều byte.
- JSON escape.
- Chuỗi JSON.
- Event object đang mở.
- Dòng CSV có quoted newline.
- Record binary có length-prefix.

Chỉ chia song song theo **ranh giới record đã xác định bằng framing/index hợp lệ**. Với Parquet row group hoặc partition files độc lập, việc phân chia thường thuận hơn một document JSON nguyên khối.

### 20.4. Merge kết quả và tính kết hợp

Tổng số nguyên không overflow theo hợp đồng có thể gộp theo chunk. Nhưng:

- Đếm duplicate cần ID/state liên chunk hoặc phân vùng theo key.
- Tìm “event đầu tiên theo thời gian” cần thứ tự/tie-break.
- Kết quả `double` reduce có thể lệch bit khi thay thứ tự cộng.
- Một chunk thất bại có thể khiến kết quả toàn bộ không được commit, hoặc phải báo partial success có chính sách.

DOP yêu cầu hợp đồng gộp được mô tả rõ; không chuyển tất cả thuật toán sang parallel chỉ vì đã phân nhỏ input.

## 21. Mô hình chi phí selective decoding: nó tiết kiệm phần nào?

### 21.1. JSON: thường tiết kiệm materialization hơn bytes

Một mô hình giản lược:

\[
T_{\text{full}}
\approx T_{\text{I/O}}
+T_{\text{decompress}}
+T_{\text{parse}}
+T_{\text{build-all}}
+T_{\text{compute}}.
\]

\[
T_{\text{projection}}
\approx T_{\text{I/O}}
+T_{\text{decompress}}
+T_{\text{scan/skip}}
+T_{\text{decode-selected}}
+T_{\text{compute}}.
\]

Nếu input vẫn cần đọc từng byte và giải nén toàn bộ, hai đường có thể có \(T_{\text{I/O}}\) và \(T_{\text{decompress}}\) gần nhau. Lợi ích chủ yếu là **giảm build-all, số object, GC** và đôi khi giảm công việc decode string/numeric values không dùng.

Nhưng projection có thể không nhanh hơn nếu:

- Tệp nhỏ, parse tree cực rẻ.
- Cần dùng phần lớn field.
- Cần truy cập lại cây nhiều lần.
- Thư viện full-bind được tối ưu tốt hơn đường parser thủ công.
- Field không dùng có cấu trúc lồng rất lớn khiến scan/skip vẫn tốn CPU.
- Code tự viết có nhiều branch, checks và allocations hơn dự kiến.

### 21.2. Columnar storage: có thể tiết kiệm I/O và decompression

Với Parquet hoặc cấu trúc vật lý có các cột/page riêng, không chọn một cột lạnh có thể **không tải chunk của cột đó**. Nếu query có filter được push xuống reader, có thể đọc ít row groups/pages hơn.

Lợi ích phụ thuộc:

- Compression/layout và kích thước page/row group.
- Cache đã nóng hay chưa.
- Metadata/statistics có dùng được không.
- Reader/engine có thực sự push projection/filter xuống I/O không.
- Số cột chọn so với tổng cột.
- Chi phí chuyển từ columnar batch sang DTO cuối.

**Không đem benchmark JSON full parse so trực tiếp Parquet projected scan rồi kết luận mọi cải thiện đến từ “projection”**: còn thay format, codec, schema, layout và I/O pattern.

### 21.3. Tính đơn giản cũng là chi phí

Một parser thủ công 300 dòng khó bảo trì hơn một lời gọi `ObjectMapper.readValue(...)` nếu tệp chỉ có vài KiB và đọc mỗi giờ. Hãy đánh giá:

\[
\text{Lợi ích} =
\text{CPU/GC/I/O tiết kiệm}
-\text{chi phí xây dựng, kiểm thử, vận hành và lỗi có thể xảy ra}.
\]

**Không tối ưu bằng partial decoding chỉ vì nó “cấp thấp hơn”.** Chọn khi workload và hồ sơ bộ nhớ/CPU chứng minh giá trị.

## 22. Benchmark và profiler: so đúng cùng công việc

### 22.1. Hai giả thuyết riêng

**Giả thuyết A:** Với JSON chứa nhiều metadata không cần, streaming token projection giảm allocation và peak heap so với full-tree parsing.

**Giả thuyết B:** Với format cột và query chọn ít cột, column projection giảm bytes thực phải đọc và thời gian scan.

Đây là hai thí nghiệm khác nhau, không nên trộn thành một kết luận.

### 22.2. Ma trận workload

| Dataset | Đặc tính | Mục đích |
|---|---|---|
| 100 records nhỏ | Metadata ít | Xem overhead parser thủ công |
| 100.000 records | 3 field dùng, 40 field bỏ | Đo allocation/GC |
| 1.000.000 records | Unknown subtree nested | Đo parse/skip CPU và depth |
| 1 record rất lớn | String/payload gần giới hạn | Kiểm tra peak per-record |
| NDJSON với dòng dài | Một record dài | Chứng minh cần line limit |
| UTF-8 đa byte chia giữa read chunks | Fragmented input | Kiểm tra incremental correctness |
| File gzip | Input compressed | Đo decompression bottleneck |
| Parquet chọn 3/100 cột | Projection có thể pushdown | Đo I/O bytes thực |
| Parquet predicate chọn 1% rows | Row-group/page pruning nếu có | Đo pruning và filter correctness |
| 50 request đồng thời | Shared heap/CPU | Đo p99, quota, backpressure |

### 22.3. Phải kiểm chứng tính đúng trước tốc độ

Cả hai đường cần trả **cùng Summary**:

```text
scannedEvents = 4
selectedPurchases = 2
totalAmountCents = 20000
```

Với dữ liệu thật:

- Thử field order bất kỳ.
- Thử null, missing, duplicate selected field, số vượt miền.
- Thử unknown nested fields và UTF-8 hợp lệ/bị lỗi.
- Thử document có trailing garbage.
- Thử schemaVersion đứng sau mảng events.
- Thử input cắt ở mọi vị trí bất lợi.

Nếu một bản parser **bỏ validation** và chạy nhanh hơn, phép so không công bằng: nó đang làm **ít công việc nghiệp vụ** hơn.

### 22.4. Cách đo trên JVM

Dùng profiler và, nếu làm microbenchmark, dùng JMH với:

- Warm-up JIT, nhiều forks/iterations.
- Input cố định, giống nhau giữa biến thể.
- Setup tạo dữ liệu nằm ngoài phép đo nếu muốn chỉ đo parse; thêm phép đo end-to-end riêng.
- Cùng JSON schema, validation và kết quả.
- Allocation bytes/op, gc.alloc.rate, GC pauses.
- CPU/op, throughput, peak heap và RSS.
- Bytes đọc thật từ nguồn, compressed/decompressed.
- Chi phí mở/đóng stream nếu đó là đường thực.
- Thử response latency khi nhiều request chạy cùng lúc.

Một số parser kết thúc rất nhanh trên input nhỏ đến mức độ phân giải timer không đủ; đừng đo `System.nanoTime()` một lần cho mỗi biến thể rồi kết luận.

### 22.5. Những con số **không** được suy từ một phép đo

- “Streaming luôn dùng O(1) RAM”: sai khi record/token/queue không bị giới hạn.
- “skipChildren giảm bytes I/O đúng bằng kích thước field đã bỏ”: thường sai với JSON text.
- “Parquet luôn bỏ qua row group theo mọi predicate”: sai nếu metadata không đủ hoặc reader không pushdown.
- “ObjectMapper luôn chậm hơn parser streaming”: không thể khẳng định cho mọi workload.
- “Zero-copy luôn rẻ hơn copy”: sai nếu lifetime/coordination lớn hơn chi phí copy.
 - “Nhiều worker làm JSON parser nhanh tuyến tính”: sai khi parser/codec/I/O là phần tuần tự.

## 23. Case study: dịch vụ thống kê sự kiện dung lượng lớn

Giả sử doanh nghiệp cần xử lý một file sự kiện bán hàng nhiều gigabyte vào cuối ngày. File chứa:

- Dữ liệu giao dịch: `eventId`, `tenantId`, `type`, `country`, `amountCents`, `currency`.
- Metadata: thiết bị, session, campaign, thông tin khách hàng.
- Envelope: `schemaVersion`, `batchId`, thời điểm tạo, checksum tùy format.
- Một số event đến trễ hoặc có thể gửi trùng sau retry.

Một yêu cầu cụ thể:

> Tính tổng tiền ở trạng thái `purchase`, quốc gia VN, tenant được phép, currency USD với số tiền tính bằng cent; bảo đảm không cộng event trùng theo chính sách nguồn và chỉ công bố khi batch hợp lệ.

### 23.1. Bước 1 — tìm đủ các field cần cho **tính đúng**

Nhìn vào phép cộng, có vẻ chỉ cần `type`, `country`, `amountCents`.

Nhưng một hệ thống thực có thể phải đọc thêm:

| Field | Vì sao cần |
|---|---|
| `tenantId` | Phân quyền, ngăn tính chéo tenant |
| `currency` | Không cộng những đơn vị tiền khác nhau |
| `eventId` | Dedupe/idempotency nếu nguồn có thể retry |
| `batchId` | Audit/checkpoint/retry |
| `schemaVersion` | Chọn decoder theo hợp đồng |
| `occurredAt` | Nếu filter có khoảng thời gian hoặc watermark |
| `type`, `country` | Predicate lựa chọn |
| `amountCents` | Giá trị tiền cần tổng |

Vì vậy “chỉ đọc trường cần dùng” **không có nghĩa** chọn ít trường nhất về mặt toán học. Nó nghĩa là chọn **đầy đủ trường cần cho validation, authorization, identity, filtering, aggregation và recovery**.

### 23.2. Bước 2 — xác định ranh giới dữ liệu

Nếu file là một JSON document lớn:

- Có thể dùng Jackson streaming parser.
- Vẫn phải parse cấu trúc envelope và mảng lớn.
- Không thể tùy tiện chia file theo byte offset để chạy nhiều worker.

Nếu nguồn là NDJSON:

- Có thể checkpoint theo offset của dòng hoàn chỉnh.
- Cần giới hạn độ dài dòng và decoder UTF-8 đúng.
- Có thể phân phối các record đã framing cho worker nếu cần, nhưng queue phải bounded.

Nếu nguồn là Parquet partition theo `event_date` và `tenantId`:

- Có thể thử partition pruning.
- Chỉ đọc cột cần cho filter/aggregate.
- Row-group metadata có thể giúp loại nhóm không phù hợp.
- Cần verify output, null semantics và chính sách duplicate xuyên file/partition.

### 23.3. Bước 3 — chỉ giữ projection nhỏ

Một representation canonical phía sau parser:

```java
record AuthorizedEventProjection(
    String tenantId,
    String eventId,
    String type,
    String country,
    String currency,
    long amountCents
) {}
```

Nếu hệ thống chỉ tính một accumulator với một tenant và đã xác thực phạm vi ở tầng nguồn, có thể không cần tạo record này cho mỗi event; parser có thể chuyển trực tiếp sang một phép `consider(...)` thuần.

Tuy nhiên nếu cần dedupe theo ID, trạng thái seen event vẫn tồn tại ở đâu đó. `Set<String>` trong RAM có thể chiếm rất nhiều bộ nhớ với hàng triệu ID; có thể cần:

- Index bền vững có giới hạn.
- Phân vùng theo khóa và lưu trạng thái qua checkpoint.
- Cơ chế dedupe của message broker/database, nếu có hợp đồng.
- TTL/watermark rõ, dựa trên thời gian giữ sự kiện và chính sách retry.

**Không che chi phí trạng thái bổ sung bằng cách chỉ đo parser.**

### 23.4. Bước 4 — xử lý có giới hạn

```mermaid
flowchart TD
    A["Nguồn có xác thực<br/>tenant/batch ID"] --> B["Giới hạn bytes & codec"]
    B --> C["Incremental parser<br/>schemaVersion"]
    C --> D["Typed projection<br/>validation"]
    D --> E["Bounded dedupe/partition"]
    E --> F["Pure aggregation<br/>per chunk"]
    F --> G["Merge + verify invariants"]
    G --> H["Staging/transaction commit"]
    H --> I["Checkpoint/ACK"]
```

Nếu nguồn không hỗ trợ việc đọc tuần tự có checkpoint ổn định, kế hoạch retry phải thay đổi tương ứng. Nếu transaction DB không thể bao phủ toàn file, cần checkpoint theo chunk và idempotency hoặc một cơ chế staging để công bố kết quả cuối chính xác.

### 23.5. Bước 5 — lựa chọn rollback và khả năng vận hành

Có hai cách triển khai:

- **Atomic publish kết quả cuối:** đọc và validate toàn file vào các accumulator/staging có giới hạn, sau đó commit một phiên bản kết quả nếu thành công.
- **Incremental commit:** xử lý từng partition/chunk, commit có ID/version và khả năng resume; kết quả cuối chỉ được coi complete khi toàn bộ chunk đã được xác nhận.

Không viết `try/catch` một lần rồi cho rằng mọi side effect có thể rollback. Nếu một worker đã gửi event hoặc ghi database, lỗi trong parser xảy ra sau đó phải được xử lý qua **idempotency/reconciliation**.

### 23.6. Đặt mục tiêu đo cụ thể

Ví dụ mục tiêu vận hành (cần hiệu chỉnh theo hệ thống thực):

- Không giữ toàn dataset trong heap.
- Không tạo domain object cho trường metadata nhạy cảm không dùng.
- Parser rejects invalid schema/format thay vì silently coercing.
- Mỗi batch có maximum input bytes, số event, deadline.
- Dữ liệu ra có traceable batch ID, schema version và counters.
- Queue và in-flight memory không tăng vô hạn.
- Thời gian xử lý/GB, peak heap, GC và error rate được quan sát.
- Kết quả giữa full reference và projected reader khớp theo hợp đồng.
- Có cơ chế hồi phục sau crash/retry mà không cộng trùng.

Đây là cách kết nối **hợp đồng dữ liệu** với **tối ưu layout và dòng xử lý**, thay vì đổi parser trước khi biết nhu cầu.

## 24. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| `Files.readString` rồi cho rằng đang streaming | Giữ cả file trong RAM | Đọc từ `InputStream`/Reader theo luồng |
| `readLine()` mà không giới hạn | Một dòng khổng lồ có thể gây OOM | Bounded line parser/byte limit |
| Decode từng chunk UTF-8 bằng decoder mới | Ký tự nhiều byte bị cắt sai | Decoder giữ state |
| Dùng regex tìm dấu `}` để tách JSON | Nhầm cấu trúc lồng nhau/escape | Parser JSON thật |
| Dùng `split(",")` cho CSV bất kỳ | Quoted comma/newline sai | Parser CSV chuẩn |
| Dùng `skipChildren()` rồi cho rằng không đọc bytes | Kết luận sai về I/O/CPU | Đo bytes, parse và allocation riêng |
| Đọc `getValueAsLong(0)` cho tiền | String/null/missing có thể thành 0 | Kiểm tra token/miền chặt |
| Bỏ `schemaVersion` vì không dùng trong công thức | Đọc sai schema tương lai | Versioned decoder |
| Bỏ `tenantId` vì chỉ tính sum | Có thể xử lý dữ liệu sai quyền | Authorization trong projection |
| Bỏ `eventId` dù cần dedupe | Cộng trùng sau retry | Giữ ID và state thích hợp |
| Chỉ kiểm tra compressed bytes | Decompression bomb | Giới hạn sau giải nén |
| Đọc whole JSON tree rồi `remove` field thừa | Đã trả chi phí materialization | Streaming projection nếu workload phù hợp |
| Tự viết TLV `cursor += length` không check | Overflow/OOB | Kiểm tra `length <= end-cursor` |
| Chỉ gọi `InputStream.skip(n)` một lần | Có thể skip thiếu | Dùng skip-exact với EOF checks |
| Gọi parser từ nhiều thread cùng lúc | Hỏng parser state | Một owner/parser, chia projection sau |
| Chia file tại offset tùy ý | Cắt giữa record/token | Framing/index hợp lệ |
| Queue unbounded phía sau parser | Memory vẫn tăng vô hạn | Backpressure và bounded queue |
| Trả kết quả trước khi parse hết document | Input lỗi ở cuối vẫn có side effect | Staging/commit boundary |
| Giả định Parquet projection luôn pushdown | Đọc nhiều cột bất ngờ | Kiểm tra query plan và bytes thực |
| Giả định row-group stats chứng minh mọi predicate | Có thể prune sai với null/NaN | Tôn trọng query semantics |
| So benchmark thiếu validation ở bản nhanh | So hai chương trình khác nghĩa | Contract tests trước khi đo |
| Thêm parsing thủ công vào file nhỏ ít đọc | Độ phức tạp tăng không đáng | Dùng API đơn giản khi đủ nhanh |

## 25. Bài tập thực hành

### Bài 1 — full parse hay selective parse?

Một file JSON 3 GB chứa 100 trường/record, yêu cầu chỉ tính tổng `amountCents` của event `purchase` ở VN.

**Yêu cầu:** so full-tree parse và streaming projection về input bytes, object allocations, memory peak và khả năng đọc lại record cũ.

**Gợi ý:** JSON text vẫn cần được parser tiến qua để tìm ranh giới; projection giảm materialization nhưng không tự có random access.

### Bài 2 — phân biệt bốn thuật ngữ

Giải thích bằng ví dụ sự khác nhau giữa *streaming I/O*, *incremental parsing*, *projection* và *predicate pushdown*.

**Gợi ý:** từng thuật ngữ giải quyết một vấn đề riêng: nguồn bytes, trạng thái parser, field, khả năng lọc gần storage.

### Bài 3 — field order

Hai input có cùng event nhưng thứ tự trường đảo:

```json
{"type":"purchase","country":"VN","amountCents":12500}
```

và:

```json
{"amountCents":12500,"country":"VN","type":"purchase"}
```

**Yêu cầu:** đề xuất parser không dựa vào thứ tự field. Khi nào mới được quyết định event có hợp lệ?

**Gợi ý:** thu giá trị đã chọn trong một projection nhỏ rồi validate ở `END_OBJECT`.

### Bài 4 — amount dạng string và missing

So sánh:

```json
{"type":"purchase","country":"VN","amountCents":0}
```

```json
{"type":"purchase","country":"VN","amountCents":"0"}
```

```json
{"type":"purchase","country":"VN"}
```

**Yêu cầu:** xác định input nào hợp lệ theo schema bài học. Vì sao `getValueAsLong(0)` là nguy hiểm?

**Gợi ý:** chỉ dạng number nguyên 0 hợp lệ, string/missing bị từ chối.

### Bài 5 — JSON lồng nhau

Một field `customer` chứa object với nhiều cấp array và dấu `}` bên trong một chuỗi JSON.

**Yêu cầu:** giải thích tại sao `indexOf('}')` không tìm đúng ranh giới. `skipChildren()` giúp gì và không giúp gì?

**Gợi ý:** parser hiểu token/escape/depth; vẫn phải tiêu thụ cấu trúc.

### Bài 6 — phân tích bộ nhớ

Một pipeline giữ tối đa 100 projection, mỗi projection trung bình 128 bytes payload, ngoài ra có parser buffer 64 KiB và accumulator nhỏ.

**Yêu cầu:** tính payload queue khoảng bao nhiêu và nêu những loại overhead còn thiếu trong ước lượng.

**Gợi ý:** 12.800 bytes payload; object/queue headers, strings, GC, buffer và metadata chưa tính.

### Bài 7 — backlog

Producer gửi 50.000 events/s; consumer xử lý 20.000 events/s.

**Yêu cầu:** tính backlog sau 60 giây nếu không có backpressure. Nếu mỗi projection trong queue giữ 2 KiB, lượng payload là bao nhiêu?

**Gợi ý:** 1.800.000 events, khoảng 3.686.400.000 bytes (3,69 GB thập phân, khoảng 3,43 GiB) nếu mỗi event chiếm 2 KiB; chưa tính object/queue overhead.

### Bài 8 — gzip input

Một file gzip dung lượng 4 MB giải nén thành 3 GB JSON.

**Yêu cầu:** đặt hai loại giới hạn nào? Vì sao chỉ dùng Content-Length không đủ?

**Gợi ý:** giới hạn compressed bytes và decompressed bytes; còn timeout/concurrency.

### Bài 9 — NDJSON và một dòng cực dài

Một NDJSON có 1 triệu dòng nhỏ và một dòng 100 MB.

**Yêu cầu:** `BufferedReader.readLine()` bảo đảm bounded memory không? Phải thêm limit nào?

**Gợi ý:** không; cần giới hạn dòng/record và byte limit.

### Bài 10 — UTF-8 bị phân mảnh

Một ký tự € có bytes `E2 82 AC`, network gửi hai lần `E2 82` và `AC`.

**Yêu cầu:** mô tả vì sao decode hai chunk độc lập có thể sai và cách khắc phục.

**Gợi ý:** dùng decoder có state hoặc parser incremental ở cấp bytes.

### Bài 11 — TLV length validation

Một TLV record có `cursor=100`, `recordEnd=120`, `length=30`.

**Yêu cầu:** có được skip payload không? Viết bất đẳng thức kiểm tra tránh overflow.

**Gợi ý:** không; `length > recordEnd-cursor=20`.

### Bài 12 — thử `skipNBytes`

Một input binary khai báo length 16 nhưng chỉ còn 5 bytes.

**Yêu cầu:** reader phải xử lý thế nào? Vì sao chỉ gọi `InputStream.skip(16)` rồi bỏ qua kết quả là sai?

**Gợi ý:** ném EOF/truncated error, không công bố record.

### Bài 13 — Protobuf unknown fields

Schema mới thêm field số 8 với payload bytes. Một reader cũ chỉ cần field 2, 3 và 4.

**Yêu cầu:** nêu điều kiện có thể bỏ field 8 và trường hợp reader vẫn phải thay đổi hợp đồng.

**Gợi ý:** skip nếu wire/schema compatibility cho phép và field mới không đổi nghĩa tiền/loại event.

### Bài 14 — Parquet projection pushdown

Một file Parquet có 100 cột, query cần 3 cột output và 2 cột filter.

**Yêu cầu:** reader có thể cần tối đa bao nhiêu cột khác nhau cho query (nếu không có overlap và không thể chỉ dùng metadata)? Vì sao không nhất thiết là 3?

**Gợi ý:** 5 cột; còn phụ thuộc metadata và execution plan.

### Bài 15 — predicate pushdown

Một row group có thống kê `amountCents` min 100 và max 500. Query lọc `amountCents > 1000`.

**Yêu cầu:** khi metadata tin cậy, có thể bỏ row group không? Nêu rủi ro nếu data có null/NaN hoặc thống kê không đáng tin.

**Gợi ý:** có thể prune trong semantics phù hợp, cần xác minh statistics có đủ tin cậy.

### Bài 16 — schema evolution

Producer thêm trường `currency`, cho phép event có amount bằng nhiều đơn vị tiền; reader cũ chỉ đọc `amountCents`.

**Yêu cầu:** tại sao tiếp tục bỏ `currency` có thể tạo tổng sai dù JSON hoàn toàn hợp lệ?

**Gợi ý:** field mới thay đổi semantics của giá trị cũ, không phải metadata lạnh.

### Bài 17 — checkpoint sau record

Một reader NDJSON commit theo chunk 1000 records rồi crash ở record thứ 2400.

**Yêu cầu:** nếu checkpoint cuối là 2000, thiết kế retry/idempotency thế nào? Có thể checkpoint ở giữa JSON string không?

**Gợi ý:** replay 2001–2400 có thể xảy ra; cần dedupe và checkpoint sau record hợp lệ.

### Bài 18 — authorization trong projection

Một stream chứa event từ hai tenant nhưng phép tính chỉ có filter country/type.

**Yêu cầu:** xác định field phải thêm vào projection và vị trí kiểm tra quyền.

**Gợi ý:** tenantId hoặc scope tương đương, xác minh tại input/record boundary, không cộng dữ liệu sai quyền.

### Bài 19 — benchmark công bằng

Một phép đo so `ObjectMapper.readTree` (có validation đầy đủ) với parser thủ công bỏ qua kiểm tra field trùng/sai kiểu.

**Yêu cầu:** phép so có công bằng không? Hãy lập danh sách thứ cần giống nhau.

**Gợi ý:** cùng schema, errors, field order, overflow policy, input bytes, output và concurrency.

### Bài 20 — lựa chọn thiết kế

Có hai workload: (A) tệp cấu hình 15 KiB, được đọc khi app khởi động; (B) NDJSON 200 GB, chỉ tính thống kê và không cần truy cập lại từng event.

**Yêu cầu:** đề xuất phương án parse cho từng workload, giải thích dựa trên độ phức tạp, RAM, I/O và bảo trì.

**Gợi ý:** A có thể dùng full typed binding; B nên streaming/projection với resource limits, checkpoints và bounded queues.

## 26. Checklist thiết kế selective decoding an toàn

- [ ] Đã xác định **format vật lý**: JSON, NDJSON, CSV, TLV, Protobuf, Avro, Parquet hay khác.
- [ ] Đã phân biệt **streaming bytes**, **incremental parsing**, **field projection** và **predicate pushdown**.
- [ ] Đã xác định **tất cả field cần cho tính đúng**, kể cả tenant, version, currency, ID và quyền.
- [ ] Đã có typed projection/accumulator rõ miền giá trị, đơn vị và nullability.
- [ ] Đã kiểm tra schemaVersion và chính sách unknown/missing/duplicate fields.
- [ ] Đã dùng parser hiểu format/escaping, không tự tách JSON bằng regex hay CSV bằng dấu phẩy.
- [ ] Đã kiểm tra **field order bất kỳ** và trailing tokens.
- [ ] Đã phân biệt number/string/null, không dùng coercion ngầm cho tiền hoặc ID.
- [ ] Đã bảo vệ overflow ở counter, sum, length, offset và limit calculation.
- [ ] Đã giới hạn compressed/decompressed bytes, token size, depth, record count và deadline.
- [ ] Đã giới hạn kích thước một NDJSON/CSV record, không chỉ tổng số record.
- [ ] Đã dùng UTF-8 decoder có trạng thái, xử lý ký tự/escape bị cắt qua chunks.
- [ ] Đã có record framing/EOF policy và kiểm tra payload bị cắt.
- [ ] Nếu skip binary field, đã kiểm tra length và skip đủ bytes.
- [ ] Nếu dùng format cột, đã kiểm tra projection/predicate có thực sự pushdown.
- [ ] Đã giới hạn queue, số worker, batch size và cardinality accumulator.
- [ ] Đã xác định input/output ownership, close/cancel/resource cleanup.
- [ ] Đã chọn chính sách all-or-nothing hoặc partial success/at-least-once một cách tường minh.
- [ ] Nếu có retry, đã có checkpoint và idempotency/deduplication phù hợp.
- [ ] Đã bảo vệ dữ liệu nhạy cảm, không log raw payload vô cớ.
- [ ] Đã chạy/reference test cho missing, duplicate, overflow, malformed encoding và schema evolution.
- [ ] Benchmark cùng correctness, đo CPU/I/O/allocation/GC/peak memory/p95/p99 trên workload thật.
- [ ] Đã đánh giá chi phí bảo trì parser tùy biến so với typed binding đơn giản.

## 27. Ghi nhớ

- **Streaming** giúp không phải giữ toàn dataset; **selective decoding/projection** giúp không phải materialize những field không dùng. Hai kỹ thuật bổ trợ nhưng không đồng nghĩa.
- Trên **JSON text**, parser thường vẫn phải đọc và xác định cấu trúc của unknown fields; `skipChildren()` chủ yếu giảm object materialization, không bảo đảm giảm bytes I/O.
- **NDJSON** phù hợp xử lý từng record, nhưng `readLine()` không có giới hạn kích thước; phải chặn record quá dài và xử lý UTF-8/line framing đúng.
- **CSV** có quoting và newline trong field; không được thay parser bằng `split(",")` trên dữ liệu tổng quát.
- Với **binary length-prefixed formats**, có thể bỏ qua payload theo offset nếu kiểm tra header, length, EOF và overflow.
- **Protobuf/Avro** cần schema compatibility; **Parquet** có thể tiết kiệm cả I/O bằng column projection và row-group pruning khi reader hỗ trợ.
- **Tập field cần dùng** bao gồm validation, authorization, schema version, currency, deduplication và commit semantics chứ không chỉ tham số của phép tính.
- **Giới hạn tài nguyên** phải bảo vệ toàn pipeline: bytes nén/giải nén, depth, token, record, queues, workers, deadline và accumulator.
- **Chưa đọc hết không phải đã commit xong**: kết quả chỉ được công bố theo chính sách all-or-nothing/partial success đã định nghĩa, kèm checkpoint và idempotency khi cần.
- **Số đo quyết định độ phức tạp đáng bỏ ra**. Với input nhỏ, full typed binding có thể dễ duy trì; với luồng rất lớn, streaming projection có thể giảm heap và GC đáng kể.

Trong Data-Oriented Programming, câu hỏi quan trọng không phải **“có thể bỏ qua bao nhiêu field?”**, mà là **“những dữ liệu nào thật sự cần để xử lý đúng, và làm sao chỉ giữ chúng trong bộ nhớ ở từng giai đoạn?”**. Khi hợp đồng, parser state, framing, ownership và tài nguyên đều rõ ràng, việc đọc từng phần và chỉ giải mã trường cần dùng trở thành một kỹ thuật thực dụng để xử lý dữ liệu lớn **mà không đánh đổi tính đúng, bảo mật và khả năng phục hồi**.
