# Đánh giá kích thước payload và chi phí tuần tự hóa dữ liệu

Một ứng dụng bán hàng gọi `GET /v1/products` để hiển thị 20 sản phẩm trên điện thoại. API trả toàn bộ 50.000 sản phẩm trong kho, mỗi sản phẩm gồm mô tả dài, danh sách ảnh, thông tin nhà cung cấp và nhiều thuộc tính mà màn hình không dùng đến. Dù backend trả `200 OK`, trải nghiệm vẫn chậm: server phải đọc và chuyển đổi hàng chục nghìn bản ghi thành JSON; gateway truyền một response lớn; điện thoại phải tải, giải mã và dựng nhiều đối tượng trong bộ nhớ.

Đội phát triển bật gzip và thấy payload trên mạng nhỏ hơn đáng kể, nhưng p95 latency không giảm như kỳ vọng. Vì sao? **Kích thước truyền qua mạng chỉ là một phần chi phí**. Dữ liệu còn phải được lấy từ nguồn, dựng thành mô hình, **tuần tự hóa** (*serialize*), có thể nén, truyền, giải nén, **giải tuần tự hóa** (*parse/deserialize*) và dùng để dựng giao diện. Nén có thể giảm số byte trên đường truyền nhưng làm tăng CPU; bỏ bớt field có thể giảm cả CPU, bộ nhớ lẫn băng thông.

Bài thuộc chương **Hiệu năng, bộ nhớ đệm và sử dụng tài nguyên** của module **INTEGRATION_API_FUNDAMENTALS**. Mục tiêu module là xây nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu và HTTP đến lỗi, phiên bản, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Vì vậy trọng tâm ở đây là **đo và tối ưu representation của API mà không phá ngữ nghĩa hợp đồng**, thay vì chạy theo một con số “JSON càng nhỏ càng tốt”.

Các endpoint, số đo và giới hạn trong bài là **ví dụ minh họa**, không phải số liệu đo từ một hệ thống thực tế. Khi tối ưu production, phải đo trên tải, dữ liệu, codec, thiết bị và network profile tương ứng.

## 1. Payload size là những “kích thước” nào?

Từ *payload* thường được dùng chung chung cho phần nội dung trao đổi qua API. Trong phân tích hiệu năng, cần đặt tên cụ thể cho từng đại lượng:

| Đại lượng | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| **Logical data size** | Số bản ghi, field, phần tử | Lượng **thông tin nghiệp vụ** consumer thực sự cần |
| **Serialized bytes** | Byte | Độ dài sau khi chuyển object thành JSON/CBOR/Protobuf ở encoding đã chọn, **trước nén** |
| **Encoded representation bytes** | Byte | Độ dài sau `Content-Encoding` như gzip/br nếu được áp dụng |
| **HTTP message/frame overhead** | Byte | Status line/headers hoặc frame/framing, tùy HTTP version |
| **Network transfer bytes** | Byte | Lượng thực truyền qua kết nối, còn chịu ảnh hưởng TLS, transport và retransmission |
| **In-memory footprint** | Byte | Object graph, chuỗi, buffer, parser/decoder, allocation và cấu trúc runtime |
| **Storage footprint** | Byte | Dữ liệu lưu, index, cache, artifact; không nhất thiết bằng JSON bytes |

Một JSON response có 1 MiB sau serialize **không** có nghĩa object graph trên server chỉ chiếm 1 MiB, hoặc client sẽ truyền đúng 1 MiB qua mạng. Những con số này cần được **đo độc lập**.

### 1.1. Đơn vị MB và MiB

- **1 kB = 1.000 byte**, **1 MB = 1.000.000 byte** (đơn vị thập phân).
- **1 KiB = 1.024 byte**, **1 MiB = 1.048.576 byte** (đơn vị nhị phân).
- **Mb/s** thường chỉ **megabit mỗi giây**, không phải MB/s.

Ví dụ một body **2 MiB** chứa:

\[
2 \times 1.048.576 = 2.097.152 \text{ byte}
\]

Ở đường truyền **8 Mb/s** lý tưởng, chỉ riêng thời gian vận chuyển phần body chưa nén có cận tính gần đúng:

\[
T_{\mathrm{body}} \approx
\frac{2.097.152 \times 8}{8.000.000}
\approx 2{,}10\ \text{giây}
\]

Đây chỉ là **mô hình thông lượng lý tưởng**: chưa tính RTT, TLS/HTTP overhead, chia sẻ đường truyền, loss, queueing, congestion, giới hạn radio/mobile và công việc CPU. Không dùng kết quả trên làm SLA “response sẽ xong trong 2,10 giây”.

### 1.2. Không chỉ đo response

Request body của `POST /bulk-import` hoặc `PATCH /products` cũng có chi phí serialize ở client, truyền mạng, parse/validate ở server. Một request có thể **nhỏ trên mạng nhưng tốn CPU xử lý** vì số phần tử lớn, nesting sâu, số chữ số rất dài hoặc validation phức tạp. Ngược lại, body ảnh/video đã nén có thể lớn nhưng không cần parse thành hàng nghìn object JSON.

Trong hợp đồng API, **giới hạn request body** và **mục tiêu response size** là hai yêu cầu khác nhau; không được lấy một ngưỡng duy nhất áp cho mọi endpoint không có lý do.

## 2. Đường đi của dữ liệu: từ DB tới consumer

```mermaid
flowchart LR
    DB[("Database / upstream")]
    M["Load + transform<br/>domain objects"]
    S["Serialize<br/>JSON / codec"]
    C["Compress<br/>nếu phù hợp"]
    N["HTTP/TLS/network"]
    D["Decompress"]
    P["Parse / deserialize"]
    UI["Consumer xử lý<br/>state / render"]
    DB --> M --> S --> C --> N --> D --> P --> UI
```

Mỗi bước có thể tạo thêm **thời gian, bộ nhớ, CPU hoặc phân bổ đối tượng**:

| Công đoạn | Chi phí chính | Tín hiệu thường thấy |
| --- | --- | --- |
| Truy vấn/lấy dữ liệu | Database CPU, I/O, số dòng, join, round trip | DB time, rows scanned/returned, pool wait |
| Mapping/model | Đọc field, tạo object, chuyển đổi ngày/decimal/enum | Allocation rate, CPU, GC pauses |
| Serialization | Duyệt object graph, tạo văn bản/binary, escaping | Serialize duration, raw bytes |
| Compression | CPU/memory codec, buffering/window | Compression duration, ratio, CPU |
| Network | Băng thông, RTT, retransmission, backpressure | Encoded bytes, TTFB, download duration |
| Decompression | CPU và bộ nhớ giải nén | Decode duration, decoded size |
| Parsing | Tạo object, kiểm tra kiểu, chuyển số và chuỗi | Parse duration, heap/GC, main-thread blocking |
| Consumer logic | Diff state, sort/filter trên client, render | Long tasks, frame drop, UI readiness |

**Đừng vội kết luận “response lớn nên mạng chậm”.** Nếu TTFB cao vì query/serialize chậm, gzip có thể không giải quyết nút thắt. Nếu phần body truyền lâu trên mạng yếu, giảm bytes truyền có thể mang lại lợi ích rõ hơn.

### 2.1. Một request đồng bộ đi qua các mốc thời gian

```mermaid
sequenceDiagram
    autonumber
    participant C as API Consumer
    participant G as Gateway
    participant S as Product API
    participant D as Database
    C->>G: GET /v1/products?limit=20
    G->>S: Forward theo hợp đồng
    S->>D: Query các field và dòng cần thiết
    D-->>S: 20 products
    Note over S: Mapping + serialize JSON
    Note over S: Encode gzip/br nếu được chọn
    S-->>G: HTTP response headers + body
    G-->>C: Truyền representation qua mạng
    Note over C: Decompress + parse + render
```

**TTFB (time to first byte)** không thuần là thời gian backend serialize: nó có thể gồm DNS/connect/TLS, queueing, gateway, server processing và thời gian bắt đầu phát body. Khi đo, tách server-side span và client-side network timings; nếu dùng streaming, TTFB có thể giảm dù tổng thời gian tải chưa giảm.

### 2.2. Chi phí thường tăng theo số lượng phần tử, nhưng không luôn tuyến tính

Một serializer đơn giản thường phải đi qua dữ liệu cần xuất và tạo bytes, nên tổng công việc thường tăng theo kích thước dữ liệu. Tuy vậy có các thành phần không tuyến tính:

- Sorting/filtering trên tập lớn.
- Object graph lồng sâu, tham chiếu vòng hoặc custom serializer.
- Nén dữ liệu có độ lặp khác nhau, thuật toán/mức nén khác nhau.
- GC/heap pressure khi nhiều response lớn xuất hiện đồng thời.
- Query N+1 khi mỗi sản phẩm kích hoạt thêm một truy vấn.

Muốn tối ưu đúng, cần **profiling và benchmark theo từng công đoạn**, không suy đoán chỉ từ raw JSON length.

## 3. JSON representation ảnh hưởng kích thước thế nào?

JSON là định dạng phổ biến vì dễ đọc và được hỗ trợ rộng, nhưng có overhead: dấu ngoặc, dấu phẩy, dấu nháy, dấu hai chấm và **tên field lặp lại** trong từng object.

Ví dụ:

```json
{
  "items": [
    {
      "id": "prod_101",
      "name": "Áo khoác",
      "unitPrice": "299000.00",
      "currency": "VND",
      "warehouseId": "WH-HCM",
      "internalSupplierComment": "Chỉ nội bộ đọc"
    },
    {
      "id": "prod_102",
      "name": "Áo thun",
      "unitPrice": "99000.00",
      "currency": "VND",
      "warehouseId": "WH-HCM",
      "internalSupplierComment": "Chỉ nội bộ đọc"
    }
  ]
}
```

Nếu client chỉ cần `id`, `name` và `unitPrice`, các field khác gây tăng bytes, serialize/parse và có thể tạo **rủi ro lộ dữ liệu**. **Tối ưu representation tốt nhất nhiều khi là không trả dữ liệu chưa được yêu cầu hoặc không được phép đọc**.

### 3.1. Tên field lặp lại

Nếu response chứa 10.000 object và một field có tên dài hơn 15 byte so với tên thay thế, phần tên field **trước nén** có thể tăng khoảng:

\[
10.000 \times 15 = 150.000\ \text{byte}
\]

Nhưng đổi `externalOrderIdentifier` thành `x` chỉ để giảm 150 kB thường **không phải bước đầu tiên**:

- Tên field là một phần **hợp đồng dữ liệu**, ảnh hưởng tính dễ hiểu và tương thích.
- JSON có độ lặp cao thường nén tốt, nên savings **sau gzip** có thể nhỏ hơn nhiều.
- Field projection, pagination và loại dữ liệu không cần thiết thường có hiệu quả lớn hơn.

Giữ tên field có nghĩa rõ ràng, chỉ đổi khi có chứng cứ về lợi ích và lộ trình versioning.

### 3.2. String, số, null và giá trị mặc định

| Biểu diễn | Kích thước/semantics cần cân nhắc |
| --- | --- |
| `"price":"299000.00"` | Có dấu nháy, nhưng giữ decimal representation chính xác theo schema |
| `"price":299000` | Ít ký tự hơn ở ví dụ này, nhưng kiểu number có semantics khác; chú ý precision ở consumer |
| `"inStock":true` | Boolean JSON, không dùng string `"true"` chỉ để thuận tiện |
| `"description":null` | Khác với field không xuất hiện nếu contract phân biệt null/missing |
| `"items":[]` | Danh sách rỗng có ý nghĩa; không tự thay bằng `null` |
| Timestamp RFC 3339 | Dài hơn epoch number trong một số trường hợp, nhưng rõ timezone/precision và khả năng tích hợp |

**Không hy sinh độ chính xác hoặc ý nghĩa dữ liệu chỉ để giảm vài byte.** Với số tiền, số nguyên lớn, timestamp và nullable field, semantics có thể quan trọng hơn savings nhỏ.

### 3.3. JSON escaping tạo thêm byte

Chuỗi có dấu nháy kép, dấu gạch chéo ngược hoặc ký tự điều khiển có thể được escape trong JSON, làm representation dài hơn dữ liệu văn bản gốc. Cùng một nội dung Unicode cũng có thể được biểu diễn bằng **ký tự UTF-8 trực tiếp** hoặc escape `\uXXXX` theo serializer, với độ dài khác nhau.

Ví dụ về sự khác nhau giữa độ dài ký tự và byte:

```javascript
const a = "A";
const b = "Á";
const c = "📦";

// Trong JavaScript, length là số UTF-16 code units:
console.log(a.length); // 1
console.log(b.length); // 1
console.log(c.length); // 2

// Byte của văn bản theo UTF-8 có thể khác:
console.log(new TextEncoder().encode(a).byteLength); // 1
console.log(new TextEncoder().encode(b).byteLength); // 2
console.log(new TextEncoder().encode(c).byteLength); // 4
```

Với JSON, **đo sau khi serialize**:

```javascript
const payload = { name: "Áo khoác", icon: "📦" };
const json = JSON.stringify(payload);
const bytes = new TextEncoder().encode(json).byteLength;
console.log({ bytes });
```

`json.length` đếm code units của chuỗi trong JS, **không** phải số byte body HTTP UTF-8. Với backend Node.js có thể dùng `Buffer.byteLength(json, "utf8")`.

### 3.4. Serialization configuration thay đổi bytes và hợp đồng

- **Whitespace/pretty print:** thêm dấu cách và newline, hữu ích khi debug nhưng thường không cần cho response production.
- **Default/null omission:** có thể giảm bytes nhưng làm thay đổi semantics nếu consumer phân biệt vắng mặt và null.
- **Date/decimal encoding:** ảnh hưởng type, độ chính xác và cách so sánh.
- **Custom property mapping:** có thể chạy logic tốn CPU hoặc truy vấn dữ liệu thêm.
- **Enum serialization:** dùng tên rõ ràng hay mã số cần thỏa thuận tương thích.
- **Field ordering:** thường không nên là yếu tố ngữ nghĩa của JSON object, nhưng có thể ảnh hưởng raw hash/fingerprint hoặc độ lặp của codec.

Không nên thay đổi toàn cục serializer setting để tối ưu một endpoint mà chưa xem ảnh hưởng tới **API contract, cache validators và các client cũ**.

## 4. Đo kích thước JSON đúng cách

### 4.1. Phân biệt bốn phép đo

Giả sử `items` chứa N sản phẩm:

```text
logicalCount       = N
serializedUtf8     = size(JSON.stringify(payload) encoded UTF-8)
compressedBytes    = size(gzip/br(serialized bytes))
transportObserved  = bytes thực trên network tại điểm đo cụ thể
```

Một phép đo đáng tin ghi rõ **điểm thu thập** và codec. Không đặt một metric chung tên `response_size` rồi lúc thì đo JSON bytes, lúc đo gzip bytes, lúc đo tổng TLS traffic.

### 4.2. Ví dụ Node.js đo JSON/gzip/brotli

```typescript
import { gzipSync, brotliCompressSync } from "node:zlib";
import { performance } from "node:perf_hooks";

type Product = {
  id: string;
  name: string;
  price: string;
};

function measurePayload(items: Product[]) {
  const payload = { items };

  const serializeStart = performance.now();
  const json = JSON.stringify(payload);
  const serializeMs = performance.now() - serializeStart;

  const utf8 = Buffer.from(json, "utf8");

  const gzipStart = performance.now();
  const gz = gzipSync(utf8);
  const gzipMs = performance.now() - gzipStart;

  const brStart = performance.now();
  const br = brotliCompressSync(utf8);
  const brotliMs = performance.now() - brStart;

  return {
    itemCount: items.length,
    utf8Bytes: utf8.byteLength,
    gzipBytes: gz.byteLength,
    brotliBytes: br.byteLength,
    serializeMs,
    gzipMs,
    brotliMs,
    gzipReductionPercent:
      100 * (1 - gz.byteLength / Math.max(utf8.byteLength, 1))
  };
}
```

**Đây là mã benchmark nhỏ, không phải pattern production.** `JSON.stringify` và `gzipSync` đồng bộ có thể chặn event loop Node.js; `Buffer.from` tạo buffer, còn `gzipSync`/`brotliCompressSync` tạo thêm buffer nữa, nên đo **có chi phí bộ nhớ** và không phù hợp đưa nguyên khối vào request handler lưu lượng cao.

Để benchmark đáng tin:

1. Dùng dataset đại diện: object ngắn/dài, tiếng Việt/Unicode, null, mảng nested, số lượng field và kích thước khác nhau.
2. Warm up runtime và chạy nhiều lượt; không lấy **một lần** làm kết luận.
3. Đo riêng serialize, compress, parse/decompress, heap peak và GC; giữ cấu hình codec cố định.
4. Chạy với concurrency và CPU profile tương tự production; đo p50/p95/p99 thay vì chỉ average.
5. Đo actual response qua gateway/CDN/browser để biết codec có thực sự được chọn và byte đã truyền.
6. Không log full payload có PII/secret chỉ để đo byte length.

### 4.3. Tỷ lệ nén phải ghi mẫu số

Giả sử JSON có **1.200.000 byte**, gzip còn **240.000 byte**. Khi đó:

\[
\text{compression ratio}=\frac{1.200.000}{240.000}=5
\]

\[
\text{size reduction}=1-\frac{240.000}{1.200.000}=80\%
\]

Tức representation sau nén nhỏ bằng **20%** ban đầu, hoặc “**nén 5:1**”. Đừng ghi mơ hồ “nén được 80%” mà không nói đang chỉ kích thước còn lại hay phần tiết kiệm.

### 4.4. Có đo được byte ở HTTP client không?

Thư viện HTTP có thể tự giải nén response. Một buffer trả về từ `response.json()` hoặc `res.data` nhiều khi là **dữ liệu đã giải nén và parse**, nên `JSON.stringify(res.data)` không phản ánh chính xác số byte thực nhận từ mạng.

Cần quan sát **header `Content-Encoding`**, transfer metrics ở transport, proxy hoặc công cụ network timing. `Content-Length` có thể vắng mặt khi response streaming/chunked và không nhất thiết cho biết toàn bộ network bytes.

## 5. Nén HTTP: giảm wire bytes nhưng không miễn phí

Trong HTTP, client có thể công bố các content codings nó hỗ trợ bằng `Accept-Encoding`. Server có thể chọn một encoding và thông báo bằng `Content-Encoding`.

### 5.1. Ví dụ thương lượng gzip

```http
GET /v1/products?limit=100 HTTP/1.1
Host: api.catalog.example
Accept: application/json
Accept-Encoding: gzip, br
Authorization: Bearer <access-token>
```

Response ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private
ETag: "products-page-1-gzip-v7"

<gzip-compressed bytes; not literal JSON text>
```

`Content-Encoding: gzip` nghĩa body **đã được gzip-encode**. Ký tự mô tả trong ví dụ không phải body thật. Client phải giải nén rồi parse JSON theo media type. `Vary: Accept-Encoding` cho cache biết representation có thể khác theo request header.

**`Content-Length` nếu được gửi, mô tả độ dài nội dung message theo byte của representation đã content-encode**, không phải độ dài JSON trước nén. Nếu server stream và không biết trước độ dài, header này có thể không được gửi; HTTP/1.1 có thể dùng chunked transfer coding, còn HTTP/2/HTTP/3 có framing riêng. Không nên gán `Content-Length` theo `json.length`.

### 5.2. Gzip và Brotli

| Coding | Lợi ích thường thấy | Đánh đổi |
| --- | --- | --- |
| `gzip` | Hỗ trợ rất rộng, thường giảm đáng kể JSON/text | Tốn CPU nén/giải nén, hiệu quả tùy nội dung |
| `br` (Brotli) | Có thể đạt kích thước tốt cho text ở một số cấu hình | Compression level cao có thể tốn CPU đáng kể |
| `identity` | Không nén, tránh chi phí codec | Wire bytes lớn hơn với dữ liệu có thể nén |

**Không mặc định br luôn tốt hơn gzip** hoặc “mức nén cao nhất luôn tối ưu”. Cần đo cả **encoded bytes, CPU time, memory, response latency và công suất đồng thời**. Body nhỏ vài trăm byte có thể không đáng nén, thậm chí nén làm response lớn hơn do format overhead.

### 5.3. JSON và dữ liệu đã nén khác nhau

JSON có từ khóa/tên field lặp lại nên thường được hưởng lợi từ nén. Ngược lại, JPEG, PNG, ZIP hoặc file đã nén thường **không giảm nhiều** khi gzip thêm, và có thể tốn CPU không cần thiết. Khi API trả ảnh/video, tránh dùng cách đánh giá size của JSON để quyết định pipeline media.

### 5.4. Nén không thay thế loại bỏ dữ liệu thừa

Nếu client chỉ cần 20 sản phẩm mà server trả 50.000, nén có thể giảm wire bytes nhưng server vẫn phải **query, allocate, map, serialize, compress** toàn bộ danh sách. Client phải **decompress/parse** lượng dữ liệu lớn và có thể giữ toàn bộ object graph.

Ưu tiên thường có lợi hơn:

1. Trả **đúng số bản ghi và field cần thiết**.
2. Định nghĩa pagination/filter/sort để không tải lại toàn bộ.
3. Áp content encoding phù hợp cho representation còn lại.
4. Cache/revalidate để tránh truyền lại khi dữ liệu không đổi.

### 5.5. Rủi ro bảo mật khi nén

Nén có thể tạo **side channel theo độ dài** nếu response trộn dữ liệu bí mật với nội dung do attacker kiểm soát và attacker có thể quan sát sự thay đổi kích thước nén. Trong các trường hợp rủi ro, cần xem xét mô hình phản chiếu dữ liệu, cookie/secret, khả năng đo size và việc dùng compression. Không suy “chạy HTTPS thì không thể có side channel qua độ dài”.

Mặt khác, payload nén nhỏ có thể **giải nén thành dữ liệu rất lớn**. API nhận body nén phải giới hạn cả **compressed bytes, decompressed bytes, nesting/element count và thời gian CPU**; không chỉ kiểm tra `Content-Length` trước khi giải nén.

## 6. Chi phí serialize và deserialize

### 6.1. Những công việc thật sự xảy ra

Khi server tạo JSON response, nó có thể phải:

- Duyệt danh sách các bản ghi hoặc object graph.
- Chuyển đổi kiểu ngày giờ, decimal, enum và identifier.
- Kiểm tra schema/field projection, loại bỏ field nhạy cảm.
- Escape chuỗi, mã hóa Unicode và xử lý null/default.
- Tạo chuỗi JSON hoặc buffer UTF-8.
- Nén representation và gửi qua HTTP stack.

Ở client, quá trình ngược lại gồm decode bytes, giải nén (nếu có), parse JSON, dựng object và kiểm tra dữ liệu. Việc parse còn có thể tạo **rất nhiều đối tượng nhỏ** và làm tăng áp lực bộ gom rác.

### 6.2. Chi phí CPU và memory là hai góc nhìn khác

Một response 1 MiB trên mạng có thể có:

```text
Domain objects (server heap)
  + JSON string (runtime representation)
  + UTF-8 output buffer
  + compression buffer/window
  + framework/request/response allocations
  + client compressed/decompressed buffers
  + parsed objects (client heap)
```

Không được cộng những lớp này thành một con số cố định: nhiều framework **stream**, tái sử dụng buffer hoặc giảm allocation; runtime khác nhau có string representation và overhead khác nhau. Để biết **peak memory**, cần đo tại thời điểm nhiều request song song, không suy từ file JSON đã lưu.

### 6.3. Đo thời gian cho từng công đoạn

Ví dụ instrument server:

```text
request_start
  -> db_query_start/end
  -> domain_mapping_start/end
  -> serialization_start/end
  -> compression_start/end
  -> first_byte_written
  -> response_stream_complete
request_end
```

Với streaming, một số công đoạn có thể **chồng lấn**. Không nhất thiết cộng mọi span duration sẽ ra tổng request latency, bởi các phần có thể chạy song song hoặc overlap. Khi viết dashboard, phân biệt **elapsed wall time, CPU time và byte throughput**.

### 6.4. Serializer có thể làm phát sinh I/O bất ngờ

Một object mapper với lazy-loaded relation có thể kích hoạt truy vấn mới khi đọc thuộc tính để serialize, tạo lỗi **N+1**:

```text
GET /products
  -> query 100 products
  -> serializer đọc mỗi product.supplier
  -> phát sinh 100 queries riêng
```

Response có thể chỉ vài kilobyte nhưng server vẫn chậm. Cần kiểm tra query plan/lazy loading, projection trực tiếp từ DB, batch fetching và cách mapping DTO; không chỉ tối ưu JSON bytes.

### 6.5. Serialization theo schema tránh xuất dữ liệu không cần thiết

Thiết kế DTO/representation rõ ràng có thể tránh:

- Serialize nhầm trường internal/secret.
- Cycle reference trong object graph.
- Lấy relation sâu không cần cho endpoint.
- Tự động tính thuộc tính phức tạp cho mọi item.
- Dùng một domain object khổng lồ cho tất cả API versions.

Đây vừa là **tối ưu hiệu năng**, vừa là **bảo vệ dữ liệu theo hợp đồng**. Không nên xuất thẳng entity/database row ra JSON rồi chỉ dựa vào việc client “không hiển thị” field nhạy cảm.

## 7. Mô hình chi phí: bytes, latency, CPU, throughput

Một mô hình khái quát:

\[
T_{\mathrm{response}} \approx
T_{\mathrm{query}} + T_{\mathrm{map}} + T_{\mathrm{serialize}} +
T_{\mathrm{compress}} + T_{\mathrm{network}} +
T_{\mathrm{decompress}} + T_{\mathrm{parse}} + T_{\mathrm{consumer}}
\]

Đây là **mô hình chuỗi giai đoạn để nhận diện chi phí**, không phải công thức đo chính xác với streaming/parallelism; các giai đoạn có thể chồng lấn. Độ trễ thực tế cũng gồm queueing, connection setup và contention.

### 7.1. Tính wire time sơ bộ

Với body sau nén `B` byte và băng thông hữu dụng `R` bit/giây:

\[
T_{\mathrm{transfer}} \approx \frac{8B}{R}
\]

Ví dụ minh họa:

| Encoded body | Băng thông lý tưởng | Thời gian tối thiểu phần body gần đúng |
| ---: | ---: | ---: |
| 2.000.000 byte | 8 Mb/s | 2,00 giây |
| 300.000 byte | 8 Mb/s | 0,30 giây |
| 20.000 byte | 8 Mb/s | 0,02 giây |
| 4.000 byte | 8 Mb/s | 0,004 giây |

Các con số **không bao gồm** RTT, TLS/framing, retries, jitter network và tải CPU. Đối với payload nhỏ, fixed latency và server processing thường chiếm phần lớn hơn so với thời gian vận chuyển byte.

### 7.2. CPU cost có thể bị khuếch đại bởi lưu lượng

Giả sử đo được **6 ms CPU** để serialize+nén một response lớn trên cấu hình đang chạy, và dịch vụ xử lý **300 response/giây** cùng loại. Công việc lý thuyết:

\[
300 \times 0{,}006 = 1{,}8\ \text{CPU-seconds/second}
\]

Tức riêng công đoạn này cần năng lực tính toán tương đương **ít nhất khoảng 1,8 CPU core bận liên tục** trong điều kiện giản lược, chưa tính scheduling/GC/database/other requests. Đây là **ước lượng capacity**, không phải dự đoán p95 latency.

Với cùng tải, nếu mapping/serialize xuống 2 ms CPU mỗi response:

\[
300 \times 0{,}002 = 0{,}6\ \text{CPU-seconds/second}
\]

Giảm CPU giúp mở headroom để chống burst, nhưng cần đo **độ ổn định, phân phối theo request và hiệu quả dưới concurrency thật**.

### 7.3. Peak heap và concurrency

Giả sử mỗi request lớn đồng thời giữ thêm **8 MiB bộ nhớ sống tạm thời** (đây là **số giả định**, không suy từ JSON bytes). Khi có 100 request đồng thời:

\[
100 \times 8\ \text{MiB} = 800\ \text{MiB}
\]

Chưa tính baseline heap, cache, GC headroom, database buffers và object khác. Vì thế **giới hạn concurrency, streaming và backpressure** có thể quan trọng hơn vài phần trăm tiết kiệm bytes. Không dùng số đo một request đơn độc để cam kết bộ nhớ của cả service.

### 7.4. Chi phí egress và năng lượng

Nếu mỗi response trung bình tiết kiệm 200 kB và có 1 triệu response:

\[
200.000 \times 1.000.000 = 200.000.000.000\ \text{byte}
= 200\ \text{GB (thập phân)}
\]

Đây là lượng bytes có thể tránh truyền **nếu cơ cấu tải giống nhau**; chi phí tiền thực còn phụ thuộc hạ tầng, CDN, vùng, pricing, cache hit và giao thức. Trên mobile, ít dữ liệu hơn có thể giảm thời gian radio/điện năng, nhưng cần đo **time to usable UI** thay vì suy rằng bytes giảm bao nhiêu thì pin tiết kiệm đúng bấy nhiêu.

## 8. Pagination, filtering và field projection: tối ưu từ gốc

Thay vì luôn trả toàn bộ sản phẩm:

```http
GET /v1/products?limit=20&sort=updatedAt:desc HTTP/1.1
Host: api.catalog.example
Accept: application/json
```

Response:

```json
{
  "items": [
    {
      "id": "prod_101",
      "name": "Áo khoác",
      "price": {"amount": "299000.00", "currency": "VND"}
    }
  ],
  "page": {
    "nextCursor": "cursor-from-server",
    "hasMore": true
  }
}
```

Ví dụ chỉ có một item để minh họa cấu trúc; `limit=20` là **giới hạn tối đa**, không yêu cầu API phải trả đúng 20 item trong mọi trường hợp.

### 8.1. Phân trang giới hạn số row trong một response

Một trang 20–100 dòng có thể giảm peak payload và độ trễ trước khi hiển thị màn hình. Tuy nhiên, nó **không miễn phí**:

- Nhiều page → nhiều request/RTT.
- Sort/filter thiếu index có thể làm DB query chậm.
- Offset sâu có thể tốn công, dễ lệch dữ liệu khi collection thay đổi.
- Cursor pagination cần định nghĩa **sort ổn định, filter, tenant scope, expiration** và cách tránh lộ dữ liệu trong cursor.

**Không chọn page size chỉ từ bytes của từng item.** Cần đo tổng user journey: bao nhiêu trang được tải, cuộn đến đâu, latency và cache behavior.

### 8.2. Field projection giúp giảm cả data work

Nếu client chỉ cần mã, tên và giá, API có thể công bố một projection:

```http
GET /v1/products?limit=20&fields=id,name,price HTTP/1.1
Host: api.catalog.example
Accept: application/json
```

Nhưng phải:

1. Có **allowlist field** và semantics ổn định; từ chối field không hỗ trợ theo policy.
2. **Phân quyền field-level**, không cho client xin `internalCost` nếu không được phép.
3. Đẩy projection xuống truy vấn/mapping khi phù hợp; nếu vẫn load toàn bộ entity thì chỉ giảm serialize và wire bytes.
4. Xác định field bắt buộc trong response khi có projection, để SDK không nhầm “thiếu” với “null”.
5. Tính đến cache key/ETag theo **URL/query/projection và quyền**, tránh trả field của user khác.

### 8.3. Filter/sort có chi phí server riêng

Một query trả ít bytes có thể vẫn **quét hàng triệu dòng**. Cần xem `rows scanned`, query plan, index, sort memory, timeout, filter allowlist và giới hạn độ phức tạp. **Payload nhỏ không chứng minh request rẻ.**

### 8.4. Batch vs N request nhỏ

Thay 100 request riêng lẻ bằng một batch có thể giảm RTT và header overhead, nhưng batch quá lớn lại tăng peak memory, serialization time và xác suất timeout. Hợp đồng batch phải có:

- Max item count và max request body bytes.
- Quy tắc partial success/error theo item.
- Idempotency khi có side effect.
- Quyền truy cập từng item, tránh lấy batch ID làm quyền.
- Deadline, response chunking hoặc async job nếu xử lý vượt giới hạn đồng bộ.

## 9. Streaming và backpressure: đừng buộc mọi thứ nằm trong một buffer

Với dữ liệu lớn, **streaming** cho phép server tạo và gửi từng phần khi có dữ liệu, giảm peak memory và có thể cải thiện **time to first byte**. Nhưng streaming không tự giảm tổng byte và không xóa mọi chi phí parse.

### 9.1. Buffered vs streaming

```mermaid
flowchart TD
    A["Tập dữ liệu lớn"]
    B["Buffered response"]
    C["Dựng toàn bộ object"]
    D["Serialize toàn bộ + buffer"]
    E["Gửi body"]
    F["Streaming response"]
    G["Fetch từng batch / row"]
    H["Serialize từng item / chunk"]
    I["Gửi có backpressure"]
    A --> B --> C --> D --> E
    A --> F --> G --> H --> I
```

**Buffered** đơn giản hơn, dễ tính `Content-Length` và thường phù hợp với body nhỏ. **Streaming** giúp giới hạn lượng dữ liệu trong bộ nhớ sống và bắt đầu gửi sớm, nhưng phải quản lý kết nối lâu, error handling giữa stream, client disconnect, flow control, rate limit và tải đồng thời.

### 9.2. Streaming JSON array và NDJSON

Với JSON array, server có thể phát:

```text
{"items":[
  {"id":"prod_101"},
  {"id":"prod_102"}
]}
```

Tuy nhiên, một consumer chỉ dùng `response.json()` thường **đợi toàn body** trước khi parse thành object. Có parser JSON streaming, nhưng SDK phải hỗ trợ và ứng dụng phải chấp nhận partial processing.

Với **NDJSON**, mỗi dòng là một JSON value độc lập:

```text
{"id":"prod_101","name":"Áo khoác"}
{"id":"prod_102","name":"Áo thun"}
```

Một media type thường gặp là `application/x-ndjson` theo thỏa thuận hệ sinh thái. **NDJSON không phải cùng representation với một JSON array**: client cần parser theo dòng, error/progress/record boundary và cách phát hiện stream bị cắt.

Không tự chuyển `application/json` sang NDJSON trong cùng version/endpoint mà không xem tương thích.

### 9.3. Backpressure ngăn server tạo nhanh hơn mạng tiêu thụ

Nếu database trả một triệu dòng/giây nhưng client chỉ nhận 100 kB/s, không có backpressure thì queue/buffer của process có thể phình to. Streaming hiệu quả phải:

- Giới hạn số batch/row đang giữ.
- Tôn trọng tín hiệu `write()`/stream readiness hoặc cơ chế flow control tương ứng.
- Dừng đọc dữ liệu khi client hủy/connection đóng.
- Có deadline, tốc độ tối thiểu hoặc giới hạn slow client theo chính sách.
- Phân quyền và lọc dữ liệu **trước khi phát từng row**.

HTTP/2/HTTP/3 flow control và HTTP/1.1 chunked transfer là **cơ chế truyền tải**, không tự bảo đảm application code đã triển khai backpressure đúng.

### 9.4. Lỗi giữa stream không thể đổi status đầu response

Nếu server đã gửi `200 OK` cùng một phần JSON rồi database lỗi, **không thể đơn giản gửi lại header `500` cho cùng response**. Consumer có thể nhận body JSON thiếu/truncated.

Các phương án:

- Với dữ liệu cần **atomic snapshot**, chuẩn bị kết quả trước khi phát hoặc dùng async export với status resource.
- Với NDJSON/event stream, định nghĩa **envelope/trailer/terminal record** để thông báo kết thúc, cùng semantics về partial results.
- Ghi request/stream outcome trong telemetry; không đánh dấu thành công chỉ vì header `200` đã gửi.
- Client phát hiện parse error/EOF và **không coi nội dung chưa đầy đủ là kết quả hoàn chỉnh**.

Streaming là một quyết định hợp đồng dữ liệu, không chỉ tối ưu transport.

## 10. JSON, Protobuf, CBOR và định dạng nhị phân: không có “định dạng nhanh nhất” chung

| Định dạng | Điểm mạnh | Đánh đổi |
| --- | --- | --- |
| **JSON** | Phổ biến trong web, dễ kiểm tra, debug, tương thích công cụ | Tên field lặp, escaping, parse/serialize và object overhead |
| **Protocol Buffers** | Schema rõ, wire format compact cho nhiều cấu trúc, tooling codegen | Cần schema/field numbering/versioning, không đọc được trực tiếp như JSON |
| **CBOR** | Binary representation hỗ trợ nhiều kiểu dữ liệu | Khả năng tương thích client/tooling tùy hệ sinh thái |
| **MessagePack** | Binary compact cho nhiều kiểu dữ liệu | Schema/tooling/semantics cần thỏa thuận |
| **CSV** | Gọn cho dữ liệu bảng phẳng/exports | Khó biểu diễn nested structures, kiểu dữ liệu và escaping cần thống nhất |
| **NDJSON** | Từng record có thể stream/parse độc lập | Không cùng schema với JSON array; cần protocol cho lỗi giữa stream |

**Chọn định dạng bằng benchmark trên dataset và workload thật.** Một binary codec có thể ít bytes hơn JSON nhưng codegen/runtime, validation, conversion hoặc debug cost lớn hơn; JSON có gzip cũng có thể đủ nhỏ. Tối ưu contract còn phụ thuộc khả năng client hỗ trợ codec và lifecycle schema.

### 10.1. Content negotiation và versioning

Nếu hỗ trợ nhiều representation, client có thể dùng `Accept`:

```http
GET /v1/products?limit=20 HTTP/1.1
Host: api.catalog.example
Accept: application/json
Accept-Encoding: gzip, br
```

Provider chỉ trả media type mà client/endpoint thực sự hỗ trợ. Nếu trả Protobuf cần media type/schema profile phù hợp và xử lý `406 Not Acceptable` khi không có representation chấp nhận được theo contract.

Khi representation phụ thuộc `Accept`, cache cần xử lý `Vary: Accept`; khi phụ thuộc `Accept-Encoding`, dùng `Vary: Accept-Encoding` phù hợp. **Vary không thay việc phân quyền**, và không nên dùng cache công khai cho dữ liệu người dùng nhạy cảm.

### 10.2. Binary format không tự giải quyết schema hoặc precision

Ngay cả với Protobuf/CBOR, cần định nghĩa:

- Field optional/default/unknown fields và quy tắc tương thích.
- Decimal, timestamp, enum và large integer.
- Kích thước tối đa, nesting và dữ liệu không tin cậy.
- Compression và integrity/security của transport.
- Cách thêm field, bỏ field, đổi ID/field number mà không làm vỡ client.

**Đổi định dạng chỉ vì payload giảm một ít mà làm nhiều client không đọc được** là một quyết định hiệu năng có chi phí tích hợp lớn.

## 11. Cache và revalidation: tránh trả lại cùng một payload

Đôi khi cách giảm network bytes hiệu quả nhất là **không chuyển lại representation khi nó chưa đổi**.

### 11.1. ETag và `If-None-Match`

Lần đầu:

```http
GET /v1/products/prod_101 HTTP/1.1
Host: api.catalog.example
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "prod_101-v7"

{"id":"prod_101","name":"Áo khoác","price":"299000.00"}
```

Client có representation đã lưu gửi:

```http
GET /v1/products/prod_101 HTTP/1.1
Host: api.catalog.example
If-None-Match: "prod_101-v7"
Accept: application/json
```

Nếu representation không đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "prod_101-v7"
Cache-Control: private, no-cache
```

`304` **không chứa response body representation**, nên tiết kiệm việc gửi JSON lại. Nhưng API vẫn có thể phải kiểm tra authorization, xác định version và xử lý request; `304` không đồng nghĩa chi phí server bằng 0.

### 11.2. Không trộn cache biến thể nén và không nén

Với cùng resource, `gzip`, `br` hoặc `identity` có thể cho **encoded bytes khác nhau**. Strong ETag phải phù hợp semantics của representation được validate; không tùy tiện dùng cùng strong validator cho các **byte representation khác nhau**. Có thể dùng ETag theo variant hoặc weak validator đúng ngữ nghĩa, cùng `Vary: Accept-Encoding`.

Với `fields=id,name` và `fields=id,name,price`, đây là hai **representation projections khác nhau**. Cache key phải xét query/representation và quyền; không dùng một cached body của tenant A cho tenant B.

### 11.3. `Cache-Control: no-store` và `no-cache` khác nhau

- `no-store` yêu cầu cache **không lưu** request/response tương ứng theo semantics HTTP.
- `no-cache` cho phép lưu nhưng **phải revalidate** trước khi reuse response.
- `private` hướng tới cache riêng tư, không phải shared cache.

Không đặt `no-store` rồi xây tính năng phụ thuộc vào việc browser luôn giữ cached representation để nhận `304`. Chọn chính sách theo dữ liệu nhạy cảm, yêu cầu cập nhật và quyền của consumer.

### 11.4. Cache làm giảm bytes nhưng có giới hạn freshness

Với API tồn kho, dữ liệu có thể thay đổi rất nhanh. Cache lâu cho response nhỏ không tự làm hệ thống đúng hơn. Cần phân biệt:

- **Cache freshness:** representation có thể được dùng lại trong bao lâu.
- **Business freshness:** tồn kho tại thời điểm nào, có thể sai lệch tới đâu.
- **Consistency:** caller có kỳ vọng thấy ngay lệnh vừa ghi của mình hay không.
- **Validation:** ETag/Last-Modified xác định response còn phù hợp không.

Một API cần công bố `asOf` hoặc freshness metadata nếu consumer ra quyết định nghiệp vụ dựa trên dữ liệu không tức thời. **Hiệu năng không nên đổi lấy hiểu sai về tính chính xác của dữ liệu**.

## 12. Dữ liệu nhị phân và Base64: tránh tăng kích thước không cần thiết

Một API đôi khi nhúng ảnh hoặc file vào JSON:

```json
{
  "productId": "prod_101",
  "imageBase64": "<very-long-base64-data>"
}
```

Base64 chuyển 3 byte thành 4 ký tự (trừ padding ở phần cuối), nên kích thước thô xấp xỉ **tăng 33,3%** trước khi tính JSON/metadata. Với `n` byte đầu vào:

\[
L_{\mathrm{base64}} = 4 \left\lceil \frac{n}{3}\right\rceil
\]

Đây là **độ dài ký tự ASCII Base64**; còn overhead của JSON và encoding. Nếu ảnh đã nén, gzip JSON thường không thu hồi được toàn bộ chi phí bổ sung.

### 12.1. Thiết kế thường phù hợp hơn

Trả **metadata và URL của media resource**:

```json
{
  "productId": "prod_101",
  "image": {
    "href": "/v1/products/prod_101/image",
    "mediaType": "image/jpeg"
  }
}
```

Ưu điểm:

- Client chỉ tải ảnh khi cần, có thể lazy-load.
- Media có `Content-Type`, cache/ETag, range request và CDN policy riêng nếu phù hợp.
- Không phải parse ảnh thành JSON string khổng lồ.
- Có thể tách quyền truy cập ảnh và metadata.

Nhưng một request ảnh bổ sung cũng có **RTT/connection overhead**. Với icon nhỏ, nhúng inline đôi khi vẫn hợp lý; cần đo tổng thời gian trang và cache behavior.

### 12.2. Không thay file URL bằng một bearer capability vô hạn

Nếu đường dẫn ảnh/file chứa token hoặc signed URL, nó có thể là credential nhạy cảm. Không ghi nguyên URL bí mật vào log, analytics hay referrer; giới hạn hiệu lực/quyền, dùng HTTPS và có quy tắc thu hồi. Tối ưu payload không được làm lộ dữ liệu media ngoài quyền.

## 13. Request body lớn: giới hạn trước, trong và sau parse

Đối với `POST /v1/products/bulk-import`, chi phí không chỉ nằm ở response. Consumer phải serialize dữ liệu; server phải nhận, có thể giải nén, parse, validate rồi ghi. Một người gọi đã xác thực vẫn có thể gửi request quá lớn hoặc quá phức tạp khiến worker cạn CPU/bộ nhớ.

### 13.1. Kích thước body khác độ phức tạp nội dung

Một request JSON 2 MiB có thể là:

- Một chuỗi mô tả dài tương đối dễ parse.
- Hàng chục nghìn object nhỏ làm tăng allocations.
- Một mảng nested nhiều tầng khiến parser/validator duyệt sâu.
- Một chuỗi số rất dài khiến xử lý kiểu số hoặc kiểm tra schema tốn công.
- Dữ liệu nén nhỏ nhưng giải nén ra hàng trăm MiB.

Vì thế “max request body = 10 MiB” **không thay thế** giới hạn số item, độ sâu, độ dài field, kiểu dữ liệu và thời gian xử lý.

### 13.2. Một profile nhập liệu minh họa

| Giới hạn | Giá trị ví dụ | Tầng thực thi |
| --- | --- | --- |
| Max encoded request body | 5 MiB | Gateway/HTTP parser, có xét content encoding |
| Max decompressed request body | 10 MiB | Decompression stream và parser |
| Max items | 2.000 product | Request schema/validation |
| Max nesting depth | 8 | JSON parser/validation policy |
| Max string length | Theo từng field | Validation schema |
| Max processing deadline | Theo SLA import | Ingress/worker |
| Max concurrent imports | Theo tenant/workload | Scheduler/quota |

Đây là ví dụ, không phải chuẩn bảo mật mặc định. Cần xác định cả **body sau transfer/content decoding**, tránh chỉ dựa vào `Content-Length` vì client có thể gửi chunked hoặc length sai/thiếu.

### 13.3. HTTP status cho các trường hợp quá giới hạn

| Tình huống | Status có thể phù hợp | Hành vi |
| --- | --- | --- |
| Request content lớn hơn giới hạn server chấp nhận | `413 Content Too Large` | Từ chối theo policy; có thể thêm `Retry-After` trong trường hợp phù hợp nếu giới hạn tạm thời |
| Content type request không được hỗ trợ | `415 Unsupported Media Type` | Consumer đổi media type/coding theo hợp đồng |
| JSON đúng cú pháp nhưng vượt `maxItems` theo nghiệp vụ | `422 Unprocessable Content` hoặc `413` tùy quy tắc | Cần công bố mã lỗi cụ thể |
| Không có representation response phù hợp với `Accept` | `406 Not Acceptable` có thể phù hợp | Consumer điều chỉnh content negotiation |
| Vượt quota tốc độ/chi phí | `429 Too Many Requests` | Backoff và retry budget; không chia nhỏ giả để vượt quota |
| Request JSON không hợp lệ | `400 Bad Request` | Không retry y nguyên |

**`413` áp cho nội dung request mà server nhận**, không phải một status bắt buộc để nói “response từ upstream quá lớn”. Nếu proxy nhập file từ nguồn ngoài và nguồn ấy trả dữ liệu quá lớn, API cần định nghĩa lỗi phù hợp riêng cho nghiệp vụ.

### 13.4. Stream và kiểm tra giới hạn thực tế

Nếu đọc cả request vào memory rồi mới kiểm tra `body.length`, server có thể đã cấp phát quá nhiều trước khi từ chối. Tốt hơn:

```text
HTTP ingress
  -> byte limit trước parse
  -> decompression có max decoded bytes + CPU/time budget
  -> parser có depth/item/string limits
  -> schema + permission checks
  -> bounded batches / async import khi cần
```

Với endpoint lớn, cân nhắc **upload file riêng** qua resource được quản lý rồi xử lý bằng job bất đồng bộ. Response `202 Accepted` khi có job status không có nghĩa body request được phép vô hạn: bước nhận file vẫn phải có hạn mức, phân quyền và chống lạm dụng.

## 14. Thiết kế ngân sách hiệu năng cho từng endpoint

Muốn biến “API phải nhanh” thành yêu cầu có thể kiểm chứng, hãy dùng **performance budget theo profile tải**:

```yaml
endpoint: "GET /v1/products"
profile: "mobile-product-list"
assumptions:
  maxPageItems: 50
  fields: [id, name, price, thumbnailUrl]
  clientNetwork: "mobile-shaped test profile"
budgets:
  maxUncompressedJsonBytesPerPage: 65536
  targetEncodedResponseBytesP95: 16384
  targetServerSerializeMsP95: 8
  targetServerLatencyMsP95: 180
  targetClientParseMsP95: 15
constraints:
  maxQueryComplexity: "documented policy"
  authenticatedFieldProjection: true
```

Các con số chỉ mô tả **một giả định ngân sách**. Cấu hình trên không phải chuẩn của một công cụ, cũng không nên được hiểu là ngưỡng hợp lý cho mọi dự án. Trong production, số mục tiêu cần được chốt từ SLO, thiết bị và network profile thực.

### 14.1. Phân biệt hard limit và target

| Loại | Ví dụ | Hệ thống phải làm gì? |
| --- | --- | --- |
| **Hard limit** | Không trả hơn 100 items/trang | Enforce bằng validation/server policy |
| **Hard request limit** | Max upload 5 MiB | Từ chối trước khi tiêu hao quá mức |
| **Performance target** | p95 serialize dưới 8 ms trên cấu hình benchmark | Đo theo tập dữ liệu/tải đã định, cảnh báo khi lệch |
| **Experience target** | Time to usable screen p95 dưới 2 giây | Đo end-to-end theo client/network |
| **Capacity budget** | X CPU-seconds serialize/giây tại traffic Y | Load test/monitoring và capacity planning |

Không biến mục tiêu p95 thành **HTTP status lỗi bắt buộc** cho một request đơn lẻ; latency target thường là SLO hoặc tiêu chí kiểm thử theo tập mẫu. Còn hard byte limit là quy tắc có thể enforce trực tiếp.

### 14.2. Đo p95 đúng cách

Nếu p95 của `serializedBytes` là 60 KiB, nghĩa khoảng 95% quan sát không lớn hơn ngưỡng ấy trong **tập đo được xác định**, chứ không có nghĩa mọi response dưới 60 KiB. Cần mô tả:

- Thời gian/cửa sổ đo.
- Loại endpoint, status, tenant và phân khúc client.
- Kích thước trang, shape dữ liệu và cache hit/miss.
- Mức concurrency và load pattern.
- Những request bị timeout, retry hoặc fail có được đưa vào thống kê không.

Nếu chỉ đo thành công `2xx`, dashboard có thể đẹp hơn khi hệ thống quá tải vì các request khó đã rơi vào nhóm lỗi. Cần xem cả **error rate và saturation**.

## 15. Worked example: từ danh sách 10.000 sản phẩm tới một trang hữu dụng

Giả sử cùng một trang web chỉ cần hiển thị **100 sản phẩm đầu tiên**. Đội phát triển xem hai phương án. Mọi kích thước là **số giả định minh họa**, không được xem là benchmark thực tế.

### 15.1. Trước tối ưu

```text
Endpoint: GET /v1/products
Trả:      10.000 products
Mỗi row:  trung bình 200 byte JSON trước nén
JSON:     xấp xỉ 2.000.000 byte (chưa tính envelope)
Gzip:     giả sử còn 300.000 byte
```

Ở mạng hữu dụng 8 Mb/s, **phần body gzip** 300.000 byte có thời gian chuyển lý tưởng khoảng:

\[
\frac{300.000 \times 8}{8.000.000}=0{,}30\ \text{giây}
\]

Mặc dù chỉ cần 100 sản phẩm, backend vẫn query/map/serialize **10.000 records**, còn client vẫn decompress và parse toàn bộ response. Chưa tính mạng, nếu mỗi row tạo nhiều object nested, bộ nhớ và CPU có thể lớn hơn đáng kể so với body gzip.

### 15.2. Sau tối ưu

```text
Endpoint: GET /v1/products?limit=100&fields=id,name,price
Trả:      tối đa 100 products
Mỗi row:  trung bình 160 byte JSON trước nén
JSON:     xấp xỉ 16.000 byte (chưa tính envelope)
Gzip:     giả sử còn 4.000 byte
```

Với 4.000 byte ở cùng 8 Mb/s:

\[
\frac{4.000 \times 8}{8.000.000}=0{,}004\ \text{giây}
\]

So sánh:

| Đại lượng | Trước | Sau | Thay đổi theo giả định |
| --- | ---: | ---: | --- |
| Số row trả | 10.000 | 100 | Giảm 99% |
| Serialized JSON body (ước lượng) | 2.000.000 B | 16.000 B | Giảm 99,2% |
| Gzip encoded bytes (giả định) | 300.000 B | 4.000 B | Giảm khoảng 98,7% |
| Transfer time body lý tưởng ở 8 Mb/s | 0,300 s | 0,004 s | Giảm khoảng 0,296 s |
| DB/serialize/parse work | Xử lý 10.000 row | Có thể xử lý gần 100 row nếu projection đẩy xuống | **Phải đo**, không suy trực tiếp theo tỷ lệ row |

Kết luận đúng **không phải** “API nhanh hơn 75 lần”. Chỉ **thời gian chuyển body giả định** giảm từ 0,300 xuống 0,004 giây, tương ứng 75 lần; tổng latency còn có chi phí cố định, query, TLS và client rendering. Đổi lại, consumer muốn xem toàn bộ 10.000 sản phẩm phải đi qua **nhiều trang**, có tổng RTT/caching khác.

### 15.3. Tối ưu có thể đổi semantics

Trước đây consumer giả định `GET /products` trả **toàn bộ dữ liệu**. Chuyển sang chỉ trả 100 mặc định mà không ghi trong contract có thể làm consumer **thiếu dữ liệu** và suy sai “chỉ có 100 sản phẩm”.

Giải pháp:

- Công bố pagination và metadata `nextCursor`/`hasMore`.
- Version hoặc thông báo deprecation nếu thay đổi hành vi mặc định ảnh hưởng client cũ.
- Dùng `totalCount` chỉ khi cần, hiểu truy vấn count có thể tốn chi phí.
- Kiểm thử client thực sự xử lý nhiều trang và không coi page cuối khi `hasMore=true`.

**Không tối ưu bytes bằng cách âm thầm cắt dữ liệu mà consumer đã được hứa sẽ nhận.**

## 16. Cách benchmark công bằng và tái lập

### 16.1. Đặt giả thuyết trước khi thử

Ví dụ:

> Khi dùng projection và page size 50 thay vì trả toàn bộ collection, chúng tôi kỳ vọng giảm raw JSON bytes và CPU serialize trên `GET /products`, đồng thời cải thiện client parse time trong mạng di động, mà không làm tăng lỗi/p95 DB time vượt mức chấp nhận.

Đặt giả thuyết **có thể bác bỏ** giúp không chọn chỉ số thuận lợi sau khi đo.

### 16.2. Ma trận benchmark

| Biến | Giá trị nên khảo sát |
| --- | --- |
| Số item | 1, 10, 50, 100, 1.000, 10.000 |
| Shape | Flat object, nested object, nullable field, list con |
| Văn bản | ASCII, tiếng Việt, emoji, chuỗi dài và chuỗi có escaping |
| Codec | JSON identity, JSON gzip, JSON Brotli nếu hỗ trợ |
| Mức nén | Cấu hình CPU-balanced và size-focused |
| Client | Desktop browser, mobile thiết bị thấp hơn, backend SDK |
| Network | LAN, băng thông giới hạn, RTT cao và packet loss có kiểm soát |
| Cache | Cold cache, warm cache, `304` revalidation |
| Concurrency | 1, tải thường, tải đỉnh/burst |
| Trạng thái | `2xx` thành công, `4xx` lỗi ngắn, `5xx`/timeout |

### 16.3. Quy trình thực hành

1. **Giữ chức năng tương đương.** So sánh cùng dữ liệu nghiệp vụ và cùng projection khi chỉ muốn đo codec. Nếu thay đổi cả page size và compression, ghi nhận đây là hai biến.
2. **Sinh dataset đại diện** và đủ biến thiên. Dữ liệu 100.000 object giống hệt nhau có thể nén vượt thực tế.
3. **Warm up** VM/JIT/cache, hoặc đo riêng cold-start nếu đó là yêu cầu.
4. Dùng timer độ phân giải phù hợp; thu nhiều mẫu, p50/p95/p99, độ lệch và số lỗi.
5. Đo ở server span và client browser/network; tách `dbMs`, `serializeMs`, `compressMs`, `encodedBytes`, `parseMs`.
6. Chạy load với concurrency thật, quan sát CPU/heap/GC, queueing và saturation.
7. Kiểm tra tính đúng đắn: dữ liệu không bị cắt, null/decimal/timestamp không thay nghĩa, fields không lộ dữ liệu.
8. Lặp lại sau deploy/CDN/gateway vì tầng trung gian có thể đổi compression, header hoặc buffering.

### 16.4. Cấu trúc bản ghi benchmark

```json
{
  "scenario": "product-list-50-gzip",
  "route": "GET /v1/products",
  "itemsReturned": 50,
  "jsonUtf8Bytes": 12500,
  "contentEncodedBytes": 3400,
  "serverSerializeMs": 3.8,
  "serverCompressMs": 1.1,
  "clientParseMs": 2.4,
  "sampleType": "illustrative-single-sample"
}
```

Các số là **ví dụ về schema đo**, không phải kết quả benchmark đã thực thi. Với thống kê chính thức, lưu thêm timestamp, codec version, device class, network profile, concurrency, sample size và histogram thay vì một record đơn lẻ.

### 16.5. Phân biệt CPU time, wall time và block event loop

Nếu serialize mất 10 ms wall time, đó không mặc nhiên là 10 ms CPU trên một core, đặc biệt với I/O, async hoặc multi-thread. Ngược lại, `JSON.stringify` đồng bộ trong Node.js có thể chiếm event loop một khoảng, gây chậm **những request khác**. Cần đo event-loop delay, GC, CPU utilization và latency đa request.

**Một microbenchmark cô lập chạy nhanh không chứng minh p99 production tốt** khi heap pressure, contention và network khác nhau.

## 17. Hướng tối ưu theo nút thắt thực tế

### 17.1. Nếu database chậm hơn serialization

Ưu tiên:

- Tối ưu query/index theo filter/sort được phép.
- Tránh N+1/lazy fetch khi serialize.
- Giới hạn row và column trả từ database.
- Giảm tính toán `count(*)` đắt đỏ nếu client không cần.
- Cache dữ liệu hợp lệ theo freshness/authorization policy.

Thay JSON bằng binary codec trong trường hợp này có thể chỉ giảm một phần rất nhỏ tổng latency.

### 17.2. Nếu CPU serialize/nén là nút thắt

Cân nhắc:

- DTO/projection nhỏ và rõ field.
- Đơn giản hóa custom mapper, loại dữ liệu trung gian không cần.
- Thử serializer/codec/mức nén khác **trên workload thật**.
- Nén tại tầng phù hợp, tránh compress hai lần.
- Sử dụng streaming hoặc worker pool khi bộ framework hỗ trợ và đã kiểm thử.
- Giới hạn concurrency, ưu tiên tác vụ có deadline.

Không nên ngay lập tức chuyển mọi response sang binary format nếu phần lớn client chỉ cần 20 item.

### 17.3. Nếu mạng là nút thắt

- Giảm số row/field và tránh nhúng media lớn.
- Bật `Content-Encoding` phù hợp cho response text vượt ngưỡng đáng nén.
- Cân nhắc cache/ETag/`304` theo quyền và freshness.
- Sử dụng pagination/cursor và lazy loading dựa vào UI.
- Hạn chế round trips thừa; batch có giới hạn khi lợi ích lớn hơn peak memory.

### 17.4. Nếu client parse/render là nút thắt

- Trả schema ngắn gọn, không giữ mọi page trong một state array vô hạn.
- Dùng pagination/virtualized list, không render hàng chục nghìn phần tử DOM đồng thời.
- Không parse cả response lớn trên main thread nếu có cách hợp lý để dùng worker/stream.
- Không chuyển object qua nhiều lớp deep-copy nếu không cần.
- Đo **time to interactive/usable**, không chỉ tốc độ network.

### 17.5. Nếu response cần toàn bộ dữ liệu thật

Với export đầy đủ cho đối soát, không nên ép API collection đồng bộ “chạy nhanh” bằng cách **cắt mất bản ghi**. Cân nhắc:

- `POST /exports` trả `202 Accepted`.
- Operation status resource theo dõi tiến độ và trạng thái cuối.
- File CSV/NDJSON có giới hạn, streaming từ kho lưu trữ, download có quyền.
- Chunking/checkpoint/restart và checksum nếu workflow cần.

Đây là lựa chọn **kiến trúc khác**, không chỉ chỉnh `limit`.

## 18. Hợp đồng HTTP: body bytes, header và lỗi

### 18.1. Request một trang có nén

```http
GET /v1/products?limit=50&fields=id,name,price HTTP/1.1
Host: api.catalog.example
Accept: application/json
Accept-Encoding: gzip, br
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private, no-cache
ETag: "products-projection-v2-gzip"

<gzip-compressed JSON bytes>
```

Phần body trong ví dụ là **placeholder mô tả dữ liệu nhị phân**, không phải literal JSON. Khi chạy thật, HTTP client giải nén trước khi parse JSON. Với API có quyền riêng theo user/tenant, shared cache phải bị chặn hoặc thiết kế một cách có phân vùng, không chỉ gắn `Vary: Accept-Encoding`.

### 18.2. Header không phản ánh “raw JSON size”

- `Content-Type` nói **loại representation**, ví dụ `application/json`.
- `Content-Encoding` nói **coding áp lên representation**, ví dụ `gzip`.
- `Content-Length` nếu có là **số byte message content đã encode**, không phải số ký tự JSON.
- `Transfer-Encoding` ở HTTP/1.1 liên quan framing truyền tải; `chunked` không phải một content encoding.
- `Vary` hướng dẫn cache xử lý request headers ảnh hưởng lựa chọn representation.
- `ETag` là validator của representation đã chọn, cần nhất quán với biến thể encoding/projection.

**Không tính tổng network cost bằng cách lấy riêng `Content-Length`** rồi bỏ TLS, HTTP framing, retransmission hoặc những request phụ. Nhưng nó vẫn là tín hiệu hữu ích cho kích thước body được content-encode khi có mặt.

### 18.3. Trả lỗi có cấu trúc cho payload limit

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7291

{
  "type": "https://api.catalog.example/problems/request-too-large",
  "title": "Nội dung yêu cầu vượt giới hạn",
  "status": 413,
  "code": "REQUEST_BODY_TOO_LARGE",
  "detail": "Yêu cầu vượt giới hạn kích thước nhập liệu cho endpoint."
}
```

Body dùng **Problem Details (RFC 9457)** với `type`, `title`, `status`, `detail`; `code` là **extension của API ví dụ**, không phải trường bắt buộc của RFC. Client nên phân loại theo HTTP status và code/type ổn định, không parse thông điệp tiếng Việt để quyết định chia nhỏ hay thử lại.

### 18.4. Khi nào lỗi không nên được retry?

`413`, `415`, `422` do dữ liệu không hợp lệ thường đòi consumer **sửa request hoặc chọn workflow khác**, không retry y nguyên. `429` có thể retry có giới hạn, tôn trọng `Retry-After` và quota; `503` cũng cần xem idempotency/side effect. Response lớn không cho phép consumer mở hàng trăm request song song để “tải nhanh hơn” nếu server đã công bố limit.

## 19. OpenAPI 3.1: thể hiện payload budget trong API contract

Ví dụ rút gọn cho collection:

```yaml
openapi: 3.1.0
info:
  title: Catalog API
  version: "1.0"
components:
  schemas:
    ProductSummary:
      type: object
      required: [id, name, price]
      properties:
        id: {type: string}
        name: {type: string, maxLength: 200}
        price:
          type: object
          required: [amount, currency]
          properties:
            amount:
              type: string
              pattern: '^[0-9]+(\.[0-9]{1,2})?$'
            currency:
              type: string
              enum: [VND]
        thumbnailUrl: {type: string, format: uri-reference}
    ProductList:
      type: object
      required: [items, page]
      properties:
        items:
          type: array
          maxItems: 100
          items: {$ref: "#/components/schemas/ProductSummary"}
        page:
          type: object
          required: [hasMore]
          properties:
            hasMore: {type: boolean}
            nextCursor: {type: [string, "null"]}
paths:
  /v1/products:
    get:
      operationId: listProducts
      description: >
        Trả tối đa limit item đã được phân quyền trong một trang.
        Bộ field id,name,price luôn có mặt; có thể yêu cầu thêm
        thumbnailUrl theo allowlist nếu có. Cursor gắn với
        filter/sort và scope đã xác thực. JSON có thể được
        content-encode bằng gzip/br theo negotiation.
      parameters:
        - name: limit
          in: query
          schema: {type: integer, minimum: 1, maximum: 100, default: 20}
        - name: fields
          in: query
          description: >
            Projection theo allowlist; luôn gồm id,name,price.
            Có thể bổ sung thumbnailUrl; không cấp thêm quyền.
          schema: {type: string}
        - name: cursor
          in: query
          schema: {type: string}
      responses:
        "200":
          description: Một trang sản phẩm được phép xem
          headers:
            ETag:
              description: Validator của representation
              schema: {type: string}
            Vary:
              description: Các header ảnh hưởng tới representation/cache
              schema: {type: string}
          content:
            application/json:
              schema: {$ref: "#/components/schemas/ProductList"}
        "304":
          description: Representation đã lưu vẫn hợp lệ với conditional request
        "400": {description: Query parameter không hợp lệ}
        "401": {description: Chưa xác thực hợp lệ}
        "403": {description: Không đủ quyền xem collection/field}
        "429": {description: Vượt quota}
```

Đây là **fragment minh họa**, chưa khai báo `securitySchemes`, schema Problem Details, đầy đủ filter/sort, headers response để báo giới hạn và các biến thể projection. Nó cũng không tự áp một `maxResponseBytes` ở HTTP: **OpenAPI schema và runtime performance budget là hai tầng kiểm soát khác nhau**.

### 19.1. Không làm schema không khớp projection

Trong fragment trên, `ProductSummary` yêu cầu `id,name,price`. Nếu API thật cho phép `fields=id,name` và bỏ `price`, response đó sẽ **không còn khớp schema này**. Có ba lựa chọn:

1. Giới hạn projection sao cho **các required fields luôn còn**, như ví dụ OpenAPI này.
2. Định nghĩa schema riêng cho mỗi projection/profile được hỗ trợ.
3. Mô hình hóa field tùy chọn với rules rõ để code generator không giả định luôn tồn tại.

Bài chọn **phương án 1** cho fragment; nếu một consumer muốn gọi `fields=id,name` để bỏ `price`, API phải **sử dụng một profile schema khác** hoặc điều chỉnh schema/contract trước. **Không chỉ lặng lẽ bỏ trường để giảm bytes**.

### 19.2. `maxItems` không bằng max byte length

`maxItems: 100` giới hạn **số phần tử**, không giới hạn mọi chuỗi/field ở mức byte. Một tên sản phẩm dài, nested data mới hoặc Unicode có thể làm body vượt dự kiến. Để enforce hard byte limit, cần kiểm tra ở serializer/output pipeline và có thiết kế response phù hợp, thay vì chờ đã stream nửa body rồi mới phát hiện vượt limit.

### 19.3. Quy tắc tương thích

| Thay đổi | Có thể ảnh hưởng gì? |
| --- | --- |
| Thêm optional field vào response | Bytes/CPU tăng; client cũ có thể bỏ qua nếu hỗ trợ unknown fields |
| Bỏ field từng required | Breaking change của consumer, không chỉ tối ưu |
| Đổi kiểu decimal string thành number | Precision, parsing và schema có thể thay đổi |
| Bật gzip/br | Cần content negotiation và proxy/client support đúng |
| Chuyển JSON array sang NDJSON | Media type, parser và error handling thay đổi |
| Giảm page size mặc định | Client cũ có thể thiếu dữ liệu nếu không biết pagination |
| Đổi ETag/Cache-Control | Cache behavior/freshness và conditional requests thay đổi |
| Thêm field projection | Cần allowlist, authz, schema và cache variant |

**Hiệu năng là một phần của hợp đồng, nhưng không được tối ưu bằng cách phá vỡ hợp đồng dữ liệu mà không quản lý phiên bản.**

## 20. Sai lầm thường gặp và cách sửa

| Nhận định sai | Vì sao sai? | Hướng xử lý |
| --- | --- | --- |
| “`JSON.stringify(obj).length` là số byte HTTP.” | JavaScript `length` đếm UTF-16 code units | Đo UTF-8 bytes sau serialize và encoded bytes riêng |
| “Gzip nhỏ hơn 80% thì toàn API nhanh hơn 80%.” | CPU, query, parsing, RTT và fixed costs vẫn tồn tại | Đo tổng latency/capacity và cost của codec |
| “Response JSON nhỏ thì DB chắc nhanh.” | Query có thể scan/sort rất nhiều row | Đo rows scanned, query plan và DB time |
| “`Content-Length` luôn có và luôn là uncompressed JSON size.” | Có thể vắng mặt; nếu gzip thì length của nội dung đã encode | Đo theo content/transfer encoding thực |
| “Đổi mọi field thành một ký tự sẽ cải thiện lớn.” | Phá schema/dễ hiểu, gzip đã giảm lặp field name | Ưu tiên projection và pagination |
| “Không trả field trong JSON nghĩa server không tốn chi phí đọc field.” | Có thể đã load full entity trước serialize | Đẩy projection xuống query/mapping |
| “Mọi response nên bật Brotli ở mức cao nhất.” | CPU/latency/heap có thể tệ, body nhỏ có thể phình | Benchmark codec và mức nén theo kích thước |
| “Streaming chắc chắn giảm tổng byte.” | Streaming chủ yếu thay buffering/latency profile | Dùng streaming khi phù hợp, đo backpressure và EOF |
| “HTTP/2 tự giải quyết object graph lớn.” | Framing/flow control không làm JSON nhỏ hơn | Giới hạn bản ghi/field và bộ nhớ |
| “Base64 chỉ tăng một chút.” | Tăng xấp xỉ 33,3% bytes thô trước overhead | Media resource riêng khi hợp lý |
| “`304` nghĩa backend không làm gì.” | Vẫn có authz/version check và HTTP overhead | Đo cache hit/revalidation cost |
| “`Cache-Control: no-store` nhưng dùng `304` dựa vào cached body.” | No-store không cho lưu response để reuse theo cache semantics | Chọn private/no-cache khi revalidation được phép |
| “Xóa field `null` không bao giờ phá client.” | Missing và null có thể khác nghĩa | Tuân schema/semantics và versioning |
| “Một request 1 MiB dùng 1 MiB RAM.” | Object/strings/buffers/GC có overhead | Đo peak heap dưới concurrency |
| “Đọc `Content-Length` đủ ngăn decompression bomb.” | Encoded bytes có thể nhỏ hơn decoded bytes rất nhiều | Giới hạn cả compressed/decoded bytes và parser complexity |
| “Trả đủ 50.000 bản ghi để client tự filter luôn tiện.” | Server/client phải xử lý dữ liệu không cần | Filter/page tại API với quyền và index |
| “Chỉ đo success responses để lấy p95.” | Các request khó có thể đã timeout/fail | Đo latency cùng error rate, saturation |
| “Chuyển binary thì luôn tiết kiệm.” | Client/tooling/schema/codec CPU có trade-off | A/B benchmark bằng workload thực |

## 21. Ma trận kiểm thử hiệu năng và tính đúng đắn

Các test nên chạy với **dataset kiểm soát**, codec/proxy có thể quan sát, fake network profile và performance counters. Ngưỡng số cụ thể phải được lấy từ contract của hệ thống thực; các ID dưới đây chỉ mô tả điều kiện cần test.

| ID | Điều kiện kiểm thử | Kỳ vọng |
| --- | --- | --- |
| PERF-01 | JSON ASCII ngắn | Serialized UTF-8 byte length được tính đúng |
| PERF-02 | JSON có tiếng Việt và emoji | Không dùng JS `string.length` làm UTF-8 bytes |
| PERF-03 | Chuỗi chứa newline, dấu nháy và backslash | Đo byte sau JSON escaping, không từ raw input |
| PERF-04 | JSON body có khoảng trắng vs minified | Cùng semantics khi parser hỗ trợ; byte length khác |
| PERF-05 | 1, 100, 10.000 item | Đo raw bytes/CPU/heap theo kích thước thực |
| PERF-06 | Dataset có nhiều tên field lặp | Đo gzip/br ratio, không giả định ratio cố định |
| PERF-07 | Dataset có dữ liệu ngẫu nhiên ít lặp | Compression ratio giảm hoặc có overhead; policy không nén vô ích |
| PERF-08 | Payload nhỏ | Đánh giá threshold nén; không bật codec vì thói quen |
| PERF-09 | Client gửi `Accept-Encoding: gzip` | Chỉ trả coding được chấp nhận theo negotiation |
| PERF-10 | Response `Content-Encoding: gzip` | Body thực gzip; client giải nén và parse đúng |
| PERF-11 | Response nén có `Content-Length` | Length khớp content-encoded message bytes nếu có |
| PERF-12 | Stream response không biết trước length | Không phát `Content-Length` sai hoặc body bị cắt |
| PERF-13 | Cache variant gzip và identity | `Vary`/ETag/cache keys đúng, không đưa nhầm representation |
| PERF-14 | `If-None-Match` match | `304` không body, authz và cache policy vẫn đúng |
| PERF-15 | `no-store` cho dữ liệu nhạy cảm | Không dựa vào stored representation để reuse |
| PERF-16 | `GET /products?limit=20` | Không trả quá page limit; metadata pagination nhất quán |
| PERF-17 | Cursor qua nhiều trang | Không mất/trùng item ngoài semantics công bố, không lẫn tenant |
| PERF-18 | `fields=id,name,price` | Chỉ field được phép và schema đúng; mapping không lộ internal field |
| PERF-19 | Caller yêu cầu field bị cấm | Field-level authz chặn, không chỉ ẩn trên UI |
| PERF-20 | Query filter kết quả ít nhưng quét nhiều | DB scan/latency được đo và có budget |
| PERF-21 | Serializer truy cập lazy relation | Detect N+1 và kiểm số query |
| PERF-22 | 100 request lớn chạy đồng thời | Heap peak/GC/CPU/concurrency limit không vượt budget |
| PERF-23 | Client mobile parse JSON lớn | Đo parse/render latency và main-thread blocking |
| PERF-24 | Client parse JSON Unicode/decimal | Không sai kiểu, mất precision hay lỗi encoding |
| PERF-25 | NDJSON stream | Parser đọc từng record đúng; media type được công bố |
| PERF-26 | Stream bị cắt giữa item | Consumer phát hiện incomplete result, không báo thành công |
| PERF-27 | Client tải chậm | Backpressure không làm queue memory tăng vô hạn |
| PERF-28 | Client ngắt stream | Server dừng xử lý/giải phóng tài nguyên theo policy |
| PERF-29 | JSON array streaming | Consumer không mặc nhiên coi partial body là JSON hoàn chỉnh |
| PERF-30 | Ảnh JPEG đã nén được gzip tiếp | Đo CPU/bytes, không mặc định cải thiện |
| PERF-31 | Binary media trong Base64 | Byte overhead đúng công thức `4ceil(n/3)` |
| PERF-32 | Request body quá max encoded bytes | Từ chối theo contract, không phân bổ body khổng lồ trước limit |
| PERF-33 | Request gzip nhỏ nhưng decoded body quá lớn | Bị chặn bởi max decoded bytes/decompression budget |
| PERF-34 | JSON nesting quá sâu hoặc quá nhiều item | Parser/schema budget được enforce |
| PERF-35 | Request content type không hỗ trợ | `415` và error code ổn định |
| PERF-36 | Đo p95 với lỗi và timeout | Dashboard không chỉ chọn `2xx` để che saturation |
| PERF-37 | Đổi compression level | So serialized CPU/encoded bytes/p95, không chỉ ratio |
| PERF-38 | Cold cache vs warm cache | Metrics tách được, không kết luận từ nhóm có lợi |
| PERF-39 | Strong ETag cùng resource nhưng encoding khác | Validator semantics đúng, không trộn byte variants |
| PERF-40 | Response projection thay đổi qua version | Consumer cũ được kiểm tra tương thích |
| PERF-41 | File export quá lớn cho synchronous endpoint | Chuyển async/stream theo hợp đồng, không trả nửa dữ liệu rồi xem thành công |
| PERF-42 | Header chứa token, body có PII | Telemetry không log raw payload/token khi đo bytes |
| PERF-43 | Field price decimal có độ chính xác cố định | Tối ưu không đổi semantics của giá |
| PERF-44 | Endpoint có status `429` khi vượt quota | Consumer backoff thay vì mở parallel requests |
| PERF-45 | Một đợt traffic spike | Kiểm p99/CPU/heap và hiệu quả load shedding |
| PERF-46 | HTTP cache có request `Accept` khác nhau | Không trả nhầm JSON/Protobuf giữa client |
| PERF-47 | Query có Unicode lớn/chuỗi dài | Hard limit và budget đúng theo byte và field |
| PERF-48 | User không đủ quyền nhưng biết cursor/report ID | Không đọc dữ liệu khác tenant qua paging/cache |

### 21.1. Acceptance criteria dạng Given–When–Then

```text
AC-PERF-01: Giới hạn một trang và schema
Given caller được phép đọc ProductSummary
And   endpoint công bố limit tối đa 100
When  client gọi GET /v1/products?limit=20
Then  response có không quá 20 items
And   có page.hasMore/nextCursor theo contract
And   không chứa field internalSupplierComment

AC-PERF-02: Nén và byte length
Given client gửi Accept-Encoding: gzip
And   server chọn gzip cho JSON response
When  client nhận message
Then  Content-Encoding là gzip
And   body bytes có thể giải nén thành JSON đúng schema
And   Content-Length nếu có khớp số byte encoded content
And   cache handling xét Vary: Accept-Encoding

AC-PERF-03: Payload limit
Given max decoded request body đã được cấu hình
When  client gửi body nén giải nén vượt giới hạn
Then  ingress dừng đọc/giải nén theo budget
And   không parse/allocate toàn bộ body vượt mức
And   response có error code ổn định và không ghi payload nhạy cảm

AC-PERF-04: Streaming không báo thành công giả
Given API đang stream NDJSON có nhiều records
When  upstream lỗi sau khi đã gửi một phần body
Then  consumer phát hiện stream không hoàn tất theo protocol
And   không đánh dấu dataset là đầy đủ
And   telemetry phản ánh stream failure

AC-PERF-05: Capacity under load
Given dataset, network profile và concurrency cố định
When  so baseline với phương án projection/pagination
Then  raw/encoded byte metrics được đo độc lập
And   server serialize CPU, heap và p95/p99 được ghi nhận
And   độ đúng của dữ liệu và quyền không thay đổi
```

**Chỉ assert “response JSON nhỏ hơn” là chưa đủ**: cần kiểm tra được **đúng dữ liệu và quyền**, không có truncation/precision loss, và hiệu năng end-to-end được cải thiện theo mục tiêu đã định.

## 22. Bài tập tình huống và hướng giải

### Tình huống A — “JS length bằng Content-Length”

Một lập trình viên tính `Content-Length = JSON.stringify(payload).length` cho response chứa tiếng Việt/emoji.

**Hướng giải:** `string.length` đếm UTF-16 code units. Đo UTF-8 bytes sau serialize; nếu gzip thì length của **encoded content**. Khi streaming không biết trước, không gán `Content-Length` tùy tiện. Để HTTP stack xử lý framing phù hợp.

### Tình huống B — “Bật gzip nhưng API vẫn chậm”

Network bytes giảm 80%, nhưng p95 latency gần như không đổi.

**Hướng giải:** Đo query, mapping/serialization, compression CPU, TTFB, network transfer và client parse. Nếu query/serialize tốn 500 ms còn network savings 40 ms, chỉ gzip khó thấy cải thiện tổng lớn. Tối ưu dữ liệu trả và DB trước.

### Tình huống C — “Đổi tất cả tên field thành x, y, z”

Team muốn giảm kích thước JSON mà không có benchmark.

**Hướng giải:** Tên field là hợp đồng; đổi có thể phá client. Lặp tên field thường nén tốt. Đo lợi ích sau gzip và ưu tiên field projection, pagination, lazy media thay vì phá semantics.

### Tình huống D — “Đã lọc field trên JSON nhưng DB vẫn tải đủ”

Response chỉ có `id,name` nhưng database query và p95 vẫn cao.

**Hướng giải:** Projection chỉ xảy ra sau khi full entity đã load. Đẩy lựa chọn column xuống query, xem N+1/lazy mapping, kiểm query plan và memory allocation, rồi benchmark lại.

### Tình huống E — “API nhận gzip 1 MB nên an toàn”

Body request chỉ 1 MiB nén, nhưng giải nén thành 800 MiB JSON.

**Hướng giải:** Cần max **decompressed bytes, nesting, element count, time/CPU** và stream limits. `Content-Length` nén không phản ánh sức nặng sau giải nén. Reject trước khi cạn tài nguyên.

### Tình huống F — “GET products trả một triệu sản phẩm”

Ứng dụng điện thoại chỉ hiển thị 20 sản phẩm mỗi màn hình.

**Hướng giải:** Pagination/cursor, projection và index; cân nhắc cache/ETag và lazy loading. Trả 20 item có thể giảm cả server/client work, không chỉ gzip bytes; kiểm compatibility nếu API cũ hứa full list.

### Tình huống G — “Dùng Base64 cho ảnh 5 MB trong JSON”

Một ảnh JPEG nhúng vào response JSON khiến mobile parse chậm.

**Hướng giải:** Base64 làm tăng raw size xấp xỉ 33,3%. Xem tách ảnh thành media resource có cache và quyền, lazy-load khi cần; cân nhắc số request tăng để ra quyết định bằng benchmark.

### Tình huống H — “NDJSON stream bị cắt vẫn hiện hoàn tất”

Client xử lý 200 records rồi connection đóng, không có tín hiệu hoàn tất, nhưng UI hiển thị đã tải đầy đủ.

**Hướng giải:** Định nghĩa protocol EOF/terminal marker hoặc tổng số records/checksum khi cần, phát hiện truncated stream, hỗ trợ resume/checkpoint. HTTP `200` đã gửi không bảo đảm phần body cuối thành công.

### Tình huống I — “Cache không phân quyền”

Gateway dùng URL làm cache key và trả response của tenant A cho tenant B vì hai request cùng `GET /products?limit=20`.

**Hướng giải:** Đây là lỗi bảo mật nghiêm trọng. Tách cache theo principal/tenant khi phù hợp hoặc không cho shared cache dữ liệu nhạy cảm; vẫn authz từng request. `Vary: Accept-Encoding` không giải quyết tenant isolation.

### Tình huống J — “p95 đẹp vì bỏ request timeout”

Dashboard tính latency chỉ cho `200`, còn các response `504` không được đưa vào phân tích.

**Hướng giải:** Theo dõi latency cùng error rate, timeout, traffic và saturation; phân tích nhóm success/error và end-to-end. Không báo cải thiện hiệu năng từ một phân phối đã loại các request khó.

### Tình huống K — “Brotli tốt hơn gzip trong microbenchmark”

Với 10.000 object giống nhau, br giảm thêm 15% bytes nhưng CPU tăng đáng kể. Production có burst lớn.

**Hướng giải:** Benchmark với dữ liệu thực, mức concurrency, CPU/heap, p95/p99 và network. Có thể dùng gzip hoặc br mức nén thấp hơn; nén tại CDN/edge khi phù hợp. **Codec tốt nhất** phụ thuộc trade-off.

### Tình huống L — “Giảm page mặc định mà không báo client”

Phiên bản mới trả 100 row thay vì toàn bộ, client cũ tưởng không còn dữ liệu sau row 100.

**Hướng giải:** Đây là breaking change nếu contract cũ hứa toàn bộ. Công bố pagination, version/migration, `hasMore`/cursor và test consumer cũ. Không lặng lẽ đổi semantics để đạt performance metric.

## 23. Checklist đánh giá payload và serialization

1. **Đích sử dụng:** consumer thực sự cần bao nhiêu row và field cho một màn hình/tác vụ?
2. **Measurement point:** đã tách logical items, UTF-8 JSON bytes, encoded bytes và network transfer chưa?
3. **Đơn vị:** MB/MiB, Mb/s/MB/s và byte vs character được ghi nhất quán?
4. **Serialization:** đã đo CPU/wall time, allocations, heap/GC và N+1 mapping?
5. **Client cost:** decompress/parse/render time trên thiết bị mục tiêu có được đo?
6. **Dataset:** có dữ liệu tiếng Việt/Unicode, null, nested, text dài và độ lặp thực?
7. **Pagination:** limit/cursor/filter/sort có ổn định, index và quota được kiểm tra?
8. **Projection:** field allowlist và field-level authorization có trước serialize; schema không bị phá?
9. **Content encoding:** gzip/br/identity được thương lượng đúng, có benchmark và threshold?
10. **HTTP semantics:** `Content-Encoding`, `Content-Length`, `Vary`, `ETag` và framing có đúng?
11. **Cache:** no-store/no-cache/private và revalidation phù hợp dữ liệu nhạy cảm/freshness?
12. **Media:** ảnh/file nhị phân có nên tách khỏi JSON Base64, có lazy-load/caching/permission?
13. **Streaming:** có backpressure, resource cleanup, deadline và phát hiện truncated content?
14. **Request limits:** có max encoded/decoded bytes, max items/nesting và error contract?
15. **Capacity:** peak concurrency, CPU-seconds/second, heap/GC và p95/p99 khi burst?
16. **Budget:** hard limits khác với performance SLO, profile thiết bị/network/tải rõ?
17. **Observability:** bytes, serialize/parse/compress duration, error rate và cache hit được ghi không lộ PII?
18. **Compatibility:** thay media type, codec, field, paging hay JSON types có kế hoạch migration?
19. **Bảo mật:** response/cache/ETag không lộ thông tin tenant và không phản chiếu secret trong log?
20. **Kiểm thử:** có hợp đồng correctness, limit, gzip/ETag variants, streaming failure và load test?

## Ghi nhớ

**Kích thước payload không phải chỉ là `JSON.stringify(...).length`, cũng không phải chỉ số byte gzip trên mạng.** Cần phân biệt **lượng dữ liệu nghiệp vụ, byte UTF-8 sau serialize, byte sau content encoding, chi phí vận chuyển và object graph trong bộ nhớ**. Serialize, compress, decompress, parse và render đều tiêu tốn CPU, heap và thời gian — thường tăng mạnh khi trả quá nhiều row/field.

Một thiết kế API có hiệu năng tốt bắt đầu bằng **đúng dữ liệu cho đúng consumer**: giới hạn và phân trang collection, field projection có phân quyền, chỉ tải media khi cần, dùng content encoding và cache/revalidation khi phù hợp; cân nhắc streaming/backpressure cho dữ liệu thật sự lớn. Sau đó **đo độc lập từng công đoạn, nhiều lần, trên tải thực tế**, xác định budget và kiểm tra tương thích. Khi các lựa chọn này được diễn đạt thành hợp đồng dữ liệu, HTTP semantics và contract tests, ta mới có thể cải thiện độ trễ, tài nguyên và băng thông **mà không đánh đổi tính đúng đắn hay bảo mật của tích hợp**.
