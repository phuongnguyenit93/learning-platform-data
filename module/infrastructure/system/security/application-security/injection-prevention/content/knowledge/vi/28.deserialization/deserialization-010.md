# Resource limit khi deserialize: chặn khuếch đại tài nguyên trước, trong và sau khi giải tuần tự hóa

> **Chương:** Deserialization  
> **Bài học:** Resource limit khi deserialize  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Nội dung bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Mô tả **deserialization** là quá trình biến một biểu diễn dữ liệu thành giá trị, đối tượng hoặc object graph trong bộ nhớ; nhận biết những bước tiêu tốn tài nguyên trước khi nghiệp vụ được chạy.
2. Phân biệt **serialized bytes**, **decompressed bytes**, **decoded text**, **parser tokens**, **độ sâu lồng nhau**, **số node/reference**, **số phần tử collection**, **object allocations** và **tài nguyên downstream**.
3. Giải thích vì sao một input nhỏ có thể dẫn đến **CPU/memory exhaustion**, stack overflow, blocking I/O, mở rộng alias/entity hoặc quá nhiều object dù không thực thi mã độc.
4. Thiết kế bộ giới hạn theo **nhiều pha**: kích thước upload, giải nén có trần, parser limits khi đọc, schema/type/shape, quotas và cô lập tiến trình.
5. Hiểu ranh giới của các API cụ thể: Python `json`/`pickle`, Java Jackson và `ObjectInputFilter`, .NET `System.Text.Json`, Node.js `JSON.parse`, YAML aliases, XML entities và binary formats.
6. Viết ví dụ defensive code và **kiểm thử có giới hạn nhỏ**; không cần tạo deserialization bomb thực sự.
7. Đảm bảo timeout/cancellation, multi-tenant fairness, retries, logs và giám sát phù hợp.
8. Phân biệt **resource-limit DoS** với **unsafe deserialization leading to code execution**, cũng như injection ở các sink phía sau.

## 1. Deserialize là gì và vì sao tốn tài nguyên?

**Serialization** chuyển dữ liệu trong bộ nhớ thành một representation có thể lưu hoặc truyền: JSON, XML, YAML, Protocol Buffers, MessagePack, Java serialized object stream, .NET-specific binary formats, v.v.

**Deserialization** làm chiều ngược lại:

```text
Bytes trên network/đĩa/queue
          |
          v
      Decode/parse
          |
          v
  Values, collections, objects
          |
          v
  Business logic / DB / renderer
```

Một parser có thể cấp phát string, array, dictionary, objects, buffers hoặc các cấu trúc tham chiếu trước khi ứng dụng nhìn thấy dữ liệu cuối. Một file trông “nhỏ” chưa chắc chỉ cần ít bộ nhớ: **biểu diễn nguồn và biểu diễn đích có chi phí khác nhau**.

Ví dụ JSON:

```json
{
  "records": [
    {"id": 1, "name": "A"},
    {"id": 2, "name": "B"}
  ]
}
```

Parser không chỉ giữ raw bytes; nó có thể tạo map cho object gốc, array, hai object con, các chuỗi và số. Với input lớn/lồng sâu hoặc có nhiều phần tử, số lượng allocations tăng nhanh.

**Resource limit khi deserialize** là việc bảo đảm không nguồn ít tin cậy nào có thể khiến parser và pipeline sử dụng **CPU, RAM, stack, I/O, thời gian hoặc concurrency** ngoài ngân sách dịch vụ cho phép.

## 2. Vì sao đây là vấn đề bảo mật?

Một request có thể không chứa code hay SQL injection nhưng vẫn gây **denial of service (DoS)** nếu parsing chiếm quá nhiều tài nguyên.

Hậu quả có thể gồm:

- API worker bị treo/chậm do parse CPU-bound.
- Tăng RAM và garbage collection, rồi bị OOM kill.
- Stack exhaustion hoặc recursion errors với cấu trúc lồng sâu.
- Tạo collection/object graph lớn gây nghẽn allocator.
- Giải nén nhiều hơn khả năng chịu tải.
- Đọc external resource hoặc schema/DTD ngoài ý định.
- Tạo quá nhiều tasks khi ánh xạ objects sang downstream work.
- Queue backlog, retries hàng loạt và ảnh hưởng giữa tenants.
- Tốn chi phí tài nguyên/cloud do input nhỏ lặp nhiều lần.

Một giới hạn đủ tốt cần ngăn **single-message explosion** lẫn **aggregate exhaustion** bởi hàng trăm requests hợp lệ về byte size.

**Deserialization DoS** không nhất thiết có RCE; việc parser không thực thi code **không có nghĩa** nó không thể bị ép xử lý cấu trúc tốn tài nguyên.

## 3. Phân biệt unsafe deserialization và resource-exhaustion DoS

| Nhóm lỗi | Cơ chế | Biện pháp trọng tâm |
|---|---|---|
| **Unsafe object deserialization** | Object metadata/hook/gadget khi khôi phục đối tượng có thể gây side effects/code execution tùy format và runtime | Tránh native object serialization từ nguồn ngoài; type allowlist, isolation |
| **Parser resource exhaustion** | Số bytes/tokens/depth/allocations lớn hoặc công việc parser không cân xứng | Budgets trước và trong parse, format limits |
| **Decompression bomb** | Nội dung nén nhỏ mở rộng thành bytes lớn | Giới hạn compressed và decompressed bytes, quota |
| **XML entity expansion** | Entity references/DTD làm mở rộng text | Reject DTD khi không cần; entity/expansion limits |
| **YAML alias amplification** | Alias/graph references tạo structure phức tạp hoặc vòng lặp | Alias/depth/node limits, safe schema và traversal hữu hạn |
| **Business amplification** | Một array hợp lệ tạo quá nhiều DB writes/notifications | Per-request items/work limits và authorization |
| **Secondary injection** | Data đã deserialize bị ghép vào SQL/template/command/HTML | Bind/escape theo sink mới, không liên quan trực tiếp tới parser limits |

Một ứng dụng có thể dùng JSON typed DTO, không có object gadgets, nhưng vẫn mất dịch vụ vì parse mảng hàng trăm nghìn phần tử. Ngược lại, input rất nhỏ trong một **native deserializer không an toàn** có thể có rủi ro khác mà memory limits không giải quyết được.

Do đó bài này tập trung vào **resource budget**, đồng thời yêu cầu không biến budget thành “giấy chứng nhận an toàn” cho format có khả năng kích hoạt code.

## 4. Threat model: ranh giới từ dữ liệu đến workload

```text
HTTP / queue / upload / cache / DB / object storage
                      |
                      v
          Byte/frame size enforcement
                      |
                      v
        Decompression / transcoding
                      |
                      v
         Format parser / token reader
                      |
             +--------+--------+
             |                 |
             v                 v
      Collection/object   External resolution,
      graph allocation    hooks/custom converters
             |                 |
             +--------+--------+
                      |
                      v
             Schema validation
                      |
                      v
         Business work / DB / render
                      |
                      v
            Response / job outcome
```

Mỗi bước có thể tiêu thụ tài nguyên **trước khi bước tiếp theo kịp reject**. Một max length check trên DTO sau khi deserialize có ích cho nghiệp vụ, nhưng đã quá muộn nếu parser đã cấp phát hàng triệu nodes.

Nguồn ít tin cậy có thể là:

- HTTP body, multipart upload.
- Websocket/message bus frames.
- Webhook của bên thứ ba.
- JSON/XML/YAML config import.
- Serialized cache entry hoặc session token.
- Database record do người dùng nhập từ trước.
- Redis/queue payload được tái phát nhiều lần.
- File nén chứa dữ liệu serialized.
- Nội dung do công cụ AI sinh hoặc phản hồi API ngoài.

**“Từ server của mình” không đồng nghĩa trusted** nếu dữ liệu đó bắt nguồn từ user hoặc hệ thống đối tác.

## 5. Có ít nhất bốn kích thước khác nhau

Một hệ thống nhận body JSON nén có thể trải qua:

```text
HTTP compressed body             20 KiB
              |
              v
Decompressed bytes              600 KiB
              |
              v
Decoded code points / tokens     nhiều nghìn
              |
              v
In-memory objects/strings        nhiều MiB
              |
              v
Downstream rows/reports          có thể lớn hơn
```

Số liệu chỉ minh họa, không phải hệ số khuếch đại cố định.

Các giới hạn cần tách:

1. **Input bytes:** lượng dữ liệu phải đọc từ transport.
2. **Decompressed bytes:** lượng bytes sau gzip/ZIP/deflate hoặc nhiều lớp nén.
3. **Parsed structure:** nodes, depth, strings, arrays, maps, references, object count.
4. **Business expansion:** số DB rows, files, emails, events, rendered pages hoặc outbound requests.

Một giới hạn chỉ ở tầng 1 không tự khống chế tầng 2–4. **Các giới hạn phải được kiểm tra trước khi nguồn tài nguyên tương ứng bị tiêu thụ quá mức.**

## 6. Bảng ngân sách đa chiều

| Ngân sách | Điều cần đo | Nên enforce ở đâu |
|---|---|---|
| Request/message bytes | Số bytes thực đọc | Proxy, body reader, queue consumer |
| Compressed size | Kích thước stream nén | Network/attachment reader |
| Decompressed size | Bytes thực xuất ra | Decompressor streaming |
| Expansion ratio | Tỷ lệ giải nén nếu cần | Decompression policy cùng trần tuyệt đối |
| Nesting depth | Độ sâu array/map/object | Parser hoặc event/token reader |
| Total nodes/tokens | Tổng node/events/object count | Streaming parser / quota-aware decoder |
| String length | Bytes/chars của từng string | Parser/string reader, thêm schema |
| Number digits | Chữ số literal số | Number parser/token constraints |
| Array length | Số item trong từng collection | Parser/container builder |
| Map entries | Số key/value entries | Parser/schema builder |
| Alias/reference count | Số alias/refs/cycles | YAML/object graph/filter |
| Memory | RAM/heap/allocations | Worker/process/container |
| CPU/elapsed time | Thời gian parse và conversion | Deadline có cơ chế cắt execution |
| Concurrency | Số jobs parse đồng thời | Queue/worker pool/rate limiting |
| Downstream operations | Rows, files, mails, RPCs | Business service transaction/quotas |

Giá trị ngân sách phụ thuộc dữ liệu hợp lệ và SLA của sản phẩm. **Không sao chép con số ví dụ vào production** khi chưa quan sát kích thước hợp lệ và mức chịu tải.

## 7. Ví dụ về budget có phân tầng

Giả sử endpoint chỉ nhận metadata nhỏ cho một đơn hàng. Một chính sách **minh họa**:

```text
compressed_request_bytes     <= 128 KiB
uncompressed_payload_bytes   <= 512 KiB
json_nesting_depth           <= 24
max_string_length            <= 4,096 characters
max_array_items              <= 100 per business collection
max_total_nodes              <= 5,000
max_object_properties        <= 50 per object
max_operations_generated     <= 100
per-job CPU/wall budget      <= deployment-specific
concurrent_parsers_per_node  <= deployment-specific
```

Các giá trị không phải chuẩn phổ quát. Với sản phẩm cần upload 100 MB tài liệu, thiết kế khác hẳn: chunking, streaming parser, batch quotas và isolated workers.

Cần chú ý:

- `max_string_length` theo **ký tự hay UTF-8 bytes**?
- `max_total_nodes` tính alias references ra sao?
- “100 items” là trong mỗi array hay trong toàn batch?
- Deadline có thực sự dừng parser CPU-bound không?
- Parser có thể tạo toàn bộ object trước khi bạn đếm không?
- Có giới hạn số requests cùng lúc và queue retries không?

**Một bảng limit được viết ra chưa phải bằng chứng đã được enforce ở đúng stage.**

## 8. Trước khi parse: giới hạn actual bytes, không chỉ Content-Length

Một HTTP client có thể không gửi `Content-Length` hoặc body có thể được truyền streaming/chunked. Proxy/framework cũng có thể thấy body sau một số transforms.

Không nên chỉ viết:

```text
if Content-Length > MAX:
    reject
else:
    read_all_body()
```

vì header có thể thiếu hoặc không mô tả kích thước mà ứng dụng sau giải nén thực sự xử lý.

Hướng đúng:

- Cấu hình request body limit ở edge/framework.
- **Đếm bytes thực đọc**, dừng ngay khi vượt quota.
- Không tích lũy toàn bộ stream vào memory trước khi kiểm tra.
- Xử lý read timeout, slow clients và transport cancellation.
- Giới hạn multipart file và từng part nếu có upload.
- Nếu có proxy decompress, biết chính xác stage nào áp giới hạn.

**Đừng phụ thuộc một header tự khai để chứng minh input nằm trong ngân sách.** Parser chỉ được nhận dữ liệu sau khi reader đã thực sự enforce trần bytes.

## 9. Python: đọc stream với trần bytes thật

Ví dụ cho một stream binary đồng bộ:

```python
MAX_JSON_BYTES = 256_000

class PayloadTooLarge(ValueError):
    pass

def read_bounded(stream, max_bytes=MAX_JSON_BYTES) -> bytes:
    if max_bytes < 1:
        raise ValueError("Invalid limit")

    data = stream.read(max_bytes + 1)

    if len(data) > max_bytes:
        raise PayloadTooLarge("Input size limit exceeded")

    return data
```

Điểm chính:

- `read(max_bytes + 1)` chỉ yêu cầu tối đa **một byte vượt trần** để xác định input quá lớn.
- `stream` phải là một binary stream có semantics đọc phù hợp; một số stream trả ít bytes hơn yêu cầu dù chưa EOF. Nếu dùng network stream, cần xử lý **loop tới EOF/budget**, không coi một lần đọc ngắn là đã hoàn tất.
- Với web framework, thường nên sử dụng body-size limiting API của framework và kiểm tra giới hạn thực tế của middleware.
- Hàm không tự giới hạn **thời gian read**; transport-level read deadlines vẫn cần.
- Không gọi `stream.read()` không giới hạn trước rồi mới xét `len`.

Trong môi trường có stream trả short read, triển khai production nên đếm bytes qua các chunks và dừng tại EOF hoặc khi vượt quota.

## 10. Bản đọc theo chunks để xử lý short-read

Một hàm tổng quát hơn:

```python
class PayloadTooLarge(ValueError):
    pass

def read_bounded_chunks(stream, max_bytes: int) -> bytes:
    if max_bytes <= 0:
        raise ValueError("Limit must be positive")

    chunks = []
    total = 0

    while True:
        remaining_plus_one = max_bytes - total + 1
        chunk = stream.read(min(8192, remaining_plus_one))

        if not chunk:
            break
        if not isinstance(chunk, bytes):
            raise TypeError("Binary stream expected")

        total += len(chunk)
        if total > max_bytes:
            raise PayloadTooLarge("Input exceeds byte budget")

        chunks.append(chunk)

    return b"".join(chunks)
```

Trong loop, nếu vượt hạn mức sẽ reject mà **không tiếp tục đọc toàn bộ** input. Mỗi chunk bị chặn bởi phần ngân sách còn lại cộng một byte.

Lưu ý:

- `read()` có thể block; cần timeout ở transport.
- Những stream đặc biệt có thể báo no-data tạm thời bằng kết quả khác, không phải EOF; dùng API phù hợp với async/nonblocking I/O.
- Danh sách chunks và `join` có thể tạo **bản sao** dữ liệu tối đa gấp đôi tại một thời điểm; cân nhắc stream parser để tránh buffering nếu payload lớn.
- Giới hạn này chỉ kiểm soát **raw bytes**, chưa phải object allocations.

## 11. Giải nén phải có trần output riêng

Một request nén nhỏ có thể giải nén thành dữ liệu lớn. Điều này có thể xảy ra trước khi JSON/XML parser nhìn thấy input.

Không nên:

```python
# Không phù hợp với compressed data từ nguồn ngoài:
decoded = gzip.decompress(compressed)
if len(decoded) > MAX:
    reject()
```

Hàm decompress toàn bộ đã có thể cấp phát rất nhiều memory **trước khi** kiểm tra `len`.

Mẫu giới hạn dữ liệu đầu ra:

```python
import gzip
from io import BytesIO

MAX_COMPRESSED_BYTES = 128_000
MAX_DECOMPRESSED_BYTES = 512_000

def decompress_gzip_bounded(compressed: bytes) -> bytes:
    if len(compressed) > MAX_COMPRESSED_BYTES:
        raise PayloadTooLarge("Compressed input too large")

    with gzip.GzipFile(fileobj=BytesIO(compressed)) as gz:
        decoded = gz.read(MAX_DECOMPRESSED_BYTES + 1)

    if len(decoded) > MAX_DECOMPRESSED_BYTES:
        raise PayloadTooLarge("Decompressed input too large")

    return decoded
```

Hàm dùng `GzipFile.read(max + 1)` để đặt trần **output mà ứng dụng yêu cầu**; sau đó phải đưa output tới parser có limits riêng.

**Cảnh báo:** behavior xác minh checksum/truncated data có thể cần đọc tới EOF theo format/library, và một decompressor có thể cấp phát buffer nội bộ khác với kích thước trả về. Với security boundary nghiêm ngặt, dùng streaming decompression API được kiểm thử, trần output **trong quá trình sinh bytes**, timeout và process quotas.

## 12. Expansion ratio không thay trần tuyệt đối

Có thể thêm giới hạn tỷ lệ:

\[
\text{ratio} = \frac{\text{decompressed bytes}}{\max(1, \text{compressed bytes})}
\]

Ví dụ reject nếu output quá lớn so với input. Nhưng chỉ dùng ratio có hai vấn đề:

1. Một compressed input **khá lớn** với ratio thấp vẫn giải nén thành output lớn vượt RAM.
2. Một input hợp lệ có tỷ lệ nén rất cao (ví dụ text lặp) có thể bị reject dù output vẫn nằm trong trần absolute an toàn.

Do đó trong nhiều sản phẩm:

- **Decompressed bytes absolute cap** là giới hạn chính.
- **Ratio cap** có thể là lớp bổ sung, tùy workload.
- **Compressed bytes cap** giới hạn network/storage input.
- **CPU/time cap** bảo vệ khi thuật toán giải nén tốn CPU hoặc input bất thường.
- **Nested archives** phải có cumulative budget theo toàn bộ cây, không reset limit mỗi entry.

Không dùng tỷ lệ như một bằng chứng toán học rằng memory allocations sau parse luôn thấp.

## 13. ZIP/TAR: giới hạn toàn bộ archive, không chỉ một entry

Khi import ZIP có các file JSON/XML:

```text
archive.zip
    |
    +-- part-1.json
    +-- part-2.json
    +-- nested-archive.zip
    +-- ...
```

Một policy chỉ kiểm tra “mỗi file nhỏ hơn 1 MiB” có thể vẫn cho **hàng nghìn entries**, khiến tổng extraction vài GB.

Cần giới hạn:

- Total compressed input bytes.
- Số entries.
- Tổng decompressed bytes **cộng dồn**.
- Max bytes mỗi entry.
- Tổng độ sâu của archive lồng nhau.
- Thời gian giải nén và giải mã.
- Tên entry/path: path traversal, absolute path, symlink, overwrite.
- Số files/processes/temporary storage.
- Nội dung JSON/XML bên trong tiếp tục có parser limits.

**Archive path traversal và decompression DoS là hai vấn đề riêng**. Một extractor có output bytes budget vẫn cần path confinement; một extractor chặn `../` vẫn cần tổng decompressed budget.

## 14. Độ sâu lồng nhau (nesting depth)

Một JSON hợp lệ có thể lồng array/object nhiều tầng:

```json
{"a": {"b": {"c": [1, 2]}}}
```

Nếu độ sâu rất lớn, parser hoặc bước mapping/validation có thể:

- Dùng call stack theo recursive descent.
- Tạo nhiều frames và objects.
- Chạm recursion/stack limits.
- Mất thời gian duyệt cấu trúc.
- Tạo output render recursion vô hạn nếu có cycles ở graph formats khác.

**Depth limit** phải ưu tiên được enforce **trong lúc parse**, trước khi engine xây xong toàn object graph. Một hàm đệ quy `validate_depth(parsed)` chỉ chạy sau parse có thể đã quá muộn.

Hãy xác định rõ parser tính depth theo array/object nesting, root level và một số token đặc biệt như thế nào; không giả định con số “32” luôn có cùng nghĩa giữa Jackson, .NET, XML và YAML.

## 15. Tổng số node khác với độ sâu

Một JSON nông vẫn có thể chứa số lượng phần tử cực lớn:

```json
{"items": [1, 2, 3, 4, 5]}
```

Nếu `items` có rất nhiều phần tử nhưng nesting depth chỉ là 2, **depth limit không bảo vệ số allocations**.

Các budgets cần độc lập:

- Max depth.
- Max nodes/tokens.
- Max array items.
- Max object properties.
- Max string length.
- Max total text bytes.
- Max decoded output bytes.
- Max business records/actions.

Ở một streaming parser, ứng dụng có thể đếm tokens/events rồi reject trước khi đưa vào collection. Nếu dùng DOM/tree decoder, kết quả được xây **trước** khi post-parse traversal được chạy; khi ấy cần raw byte cap đủ chặt hoặc parser có khả năng limit nội tại.

## 16. Strings và numbers cũng có thể gây chi phí

Một JSON có thể có một string rất dài:

```json
{"description": "nội dung..."}
```

Hoặc một literal số có nhiều chữ số, exponents lớn hoặc định dạng cần xử lý tốn chi phí.

Rủi ro:

- Chuyển UTF-8 sang Unicode string có allocation khác raw bytes.
- String duplication/copying khi framework map DTO.
- Unicode normalization hoặc regex chạy trên string dài.
- Parsing big integers/decimals tốn CPU và RAM.
- Converters tùy biến có thể thực hiện I/O hoặc tính toán nặng.
- Logs/debug output vô tình nhân đôi nội dung.
- Vòng render/SQL thao tác trên text dài ngoài quota.

Cần kiểm tra:

1. Max string bytes/chars **trong parser khi có hỗ trợ**.
2. Max numeric literal length.
3. Chính sách numeric ranges/types của DTO.
4. Max cumulative string bytes.
5. Input encoding và invalid UTF sequences.
6. Downstream field constraints.

**Số chữ số của JSON number không đồng nghĩa độ lớn số học**; ví dụ exponents có thể nhỏ về số bytes nhưng vượt range. Cần xử lý cả **lexical limits** và **semantic range**.

## 17. Object graph, references, alias và cycle

Không phải mọi serialization format chỉ mô tả cây đơn giản. Một số hỗ trợ **shared references** hoặc **cycles**.

Ví dụ khái niệm:

```text
root
  | \
  |  \
  v   v
object A ----> object B
  ^               |
  +---------------+
```

Một deserializer có thể cần:

- Bảng mapping object identifiers/references.
- Số lượng objects lớn.
- Cycles trong graph.
- Allocations cho arrays/collections.
- Hook/converter logic khi rehydrate.
- Recursive traversal sau parse có nguy cơ chạy vô hạn nếu không có `visited` set.

**Depth limit trên đường duyệt cây không đủ để tính chi phí graph có cycles.** Cần giới hạn số unique objects, references, edges và cấu trúc nào được phép.

Với JSON thuần không có identity references theo chuẩn, parser tạo tree. Nhưng các frameworks có thể hỗ trợ special reference metadata hoặc custom converters; khi đó phải review policy của layer đó.

## 18. YAML aliases: safe loader không nhất thiết là resource limit

YAML hỗ trợ anchors và aliases. Một dạng đơn giản:

```yaml
defaults: &defaults
  retries: 2
  enabled: true
service_a: *defaults
service_b: *defaults
```

Đây là tính năng hợp lệ. Tuy nhiên aliases có thể tạo **cấu trúc chia sẻ phức tạp**, chains hoặc cycles tùy parser/representation.

Lưu ý:

- `safe_load` thường giảm rủi ro khởi tạo Python objects tùy ý, nhưng **không mặc nhiên đặt mọi limit alias, depth, node và thời gian**.
- Alias có thể không copy toàn bộ subgraph ngay khi parse; memory/CPU khuếch đại có thể xảy ra **sau đó** khi ứng dụng deep copy, serialize lại hoặc flatten.
- Một tree traversal không có cycle detection có thể treo vô hạn với graph có references.
- Cần loader/streaming APIs có alias/depth limits phù hợp, hoặc **chính sách không cho anchors/aliases** nếu config contract không cần.
- Không tin YAML chỉ vì file do build pipeline tạo; nó có thể bắt nguồn từ một bản ghi/config user đã sửa.

Nếu nghiệp vụ chỉ cần một subset YAML nhỏ, **giới hạn subset** dễ review hơn hỗ trợ toàn bộ tính năng YAML.

## 19. XML entity expansion và deserialization budgets

Với XML, DTD/entities có thể khiến output lớn hơn input do **entity expansion**, kể cả khi network đã bị chặn.

Ví dụ nhỏ để hiểu semantics, không phải payload gây tải:

```xml
<!DOCTYPE data [
  <!ENTITY a "ha">
  <!ENTITY b "&a;&a;">
]>
<data>&b;</data>
```

Nếu parser cho phép DTD và expansion, text sau parse có thể dài hơn source representation tại vị trí reference. Các biến thể nhiều tầng hoặc lặp entity có thể tạo CPU/memory pressure lớn.

Phòng vệ:

- Với XML API không cần DTD, **reject DOCTYPE**.
- Disable external general/parameter entities và external DTD loads.
- Đặt entity expansion limits nếu bắt buộc dùng DTD.
- Giới hạn overall bytes, depth, nodes và text length.
- Kiểm soát XInclude, schema imports và XSLT resource loading ở từng stage.
- Áp CPU/memory quotas và test parser version thực tế.

**Giới hạn JSON depth không tự bảo vệ XML parser.** Mỗi format có những cơ chế khuếch đại riêng.

## 20. JSON không có YAML aliases nhưng vẫn có DoS

JSON cơ bản không định nghĩa references/cycles như một phần giá trị chuẩn. Điều đó giảm một loại rủi ro, nhưng JSON vẫn có thể gây:

- Nesting depth rất lớn.
- Array/object có nhiều phần tử.
- String lớn hoặc nhiều string nhỏ.
- Numeric conversions đắt.
- UTF decoding errors và pathological Unicode.
- Business workload amplification sau parse.
- Duplicate keys gây khác biệt semantics giữa parsers.
- Custom polymorphic type handling hoặc converters theo framework.
- Parser recursion/stack exhaustion.

**JSON an toàn hơn native object deserialization ở khía cạnh không mặc định rehydrate arbitrary runtime classes, nhưng không “miễn nhiễm DoS”.**

Khi dùng JSON DTO typed, kiểm tra độ sâu và số lượng khi parse; sau đó validate schema/authorization. Nếu payload lớn theo nghiệp vụ, chọn streaming/event parser thay vì tree load vô điều kiện.

## 21. Duplicate keys và những khác biệt parser

Một JSON object có thể chứa key lặp:

```json
{"role": "viewer", "role": "admin"}
```

Đây không phải trực tiếp là resource bomb, nhưng duplicate keys có thể gây **schema confusion** nếu gateway, validator và business service diễn giải khác nhau.

Ví dụ rủi ro:

1. Gateway/validator lấy **giá trị đầu tiên**.
2. Application parser lấy **giá trị cuối**.
3. Hệ thống kiểm tra một role nhưng dùng một role khác.

Về resource budgets, nhiều key trùng cũng có thể được parser xử lý từng lần dù map cuối chỉ giữ một entry.

Phòng vệ:

- Có chính sách **reject duplicate keys** với message metadata có yêu cầu nhất quán.
- Dùng parser có option báo duplicate, hoặc streaming token validation.
- Đặt max properties/tokens trên **raw token stream**, không chỉ đếm keys trong object cuối.
- Test gateway + application parse thống nhất.
- Không giả định `dict`/map sau parse bảo toàn số lần key xuất hiện.

Đây là ví dụ cho thấy **limits và schema interpretation** cần được thực hiện ở điểm tương thích với cách parser xử lý.

## 22. Python json.loads: kiểm soát bytes trước rồi mới parse

Python stdlib `json.loads` là API tiện dụng để tạo object trong bộ nhớ, không cung cấp đầy đủ options để đặt **max depth/total nodes trong quá trình parse**.

Có thể dựng một wrapper cho **payload nhỏ, có byte cap chặt**:

```python
import json
import math

MAX_BODY_BYTES = 64_000

class InvalidPayload(ValueError):
    pass

def reject_nonfinite_constant(token):
    raise InvalidPayload("Non-finite number is not allowed")

def bounded_integer(token):
    digits = token.removeprefix("-")
    if len(digits) > 18:
        raise InvalidPayload("Integer literal too long")
    return int(token)

def bounded_float(token):
    if len(token) > 48:
        raise InvalidPayload("Float literal too long")
    value = float(token)
    if not math.isfinite(value):
        raise InvalidPayload("Non-finite number is not allowed")
    return value

def reject_duplicate_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise InvalidPayload("Duplicate JSON key")
        out[key] = value
    return out

def parse_small_json(raw: bytes):
    if type(raw) is not bytes:
        raise InvalidPayload("Expected bytes")
    if not (1 <= len(raw) <= MAX_BODY_BYTES):
        raise InvalidPayload("JSON byte size limit exceeded")

    try:
        text = raw.decode("utf-8")
        return json.loads(
            text,
            parse_int=bounded_integer,
            parse_float=bounded_float,
            parse_constant=reject_nonfinite_constant,
            object_pairs_hook=reject_duplicate_pairs
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError,
            OverflowError) as exc:
        raise InvalidPayload("Invalid JSON") from exc
```

Trong ví dụ, `parse_int` và `parse_float` đặt giới hạn lexical cho số; `parse_constant` chặn các giá trị non-standard như NaN/Infinity do Python JSON decoder có thể nhận mặc định.

**Giới hạn quan trọng:** `json.loads` **vẫn phải xây phần lớn hoặc toàn bộ tree trước khi ứng dụng có thể kiểm tra tổng nodes/depth**. Wrapper này phù hợp khi raw bytes được giới hạn đủ nhỏ để chấp nhận worst-case parser memory. Với payload lớn hoặc người gửi đối kháng cao, cần **streaming parser có limits trong lúc đọc**, không chỉ post-parse validation.

## 23. Python: kiểm tra depth/nodes sau parse là defense-in-depth

Với tree JSON nhỏ đã được byte-cap, ta có thể kiểm tra cấu trúc sau parse:

```python
class InvalidPayload(ValueError):
    pass

def validate_tree_budget(root,
                         max_depth=24,
                         max_nodes=2000,
                         max_array_items=100,
                         max_properties=50,
                         max_text_chars=4096):
    stack = [(root, 1)]
    nodes = 0

    while stack:
        node, depth = stack.pop()
        nodes += 1

        if nodes > max_nodes or depth > max_depth:
            raise InvalidPayload("JSON structure too large")

        if isinstance(node, str) and len(node) > max_text_chars:
            raise InvalidPayload("JSON string too long")

        if isinstance(node, list):
            if len(node) > max_array_items:
                raise InvalidPayload("Too many array items")
            stack.extend((child, depth + 1) for child in node)

        elif isinstance(node, dict):
            if len(node) > max_properties:
                raise InvalidPayload("Too many properties")
            for key, value in node.items():
                if len(key) > max_text_chars:
                    raise InvalidPayload("Key too long")
                stack.append((value, depth + 1))

    return root
```

**Caveat lớn:** đây là **post-parse** validator; không thể ngăn allocations đã xảy ra trong `json.loads`. Nó ngăn dữ liệu vượt contract đi vào business logic và giúp giới hạn downstream work sau khi parser hoàn thành.

Với JSON thuần tree, không có cycles. **Không áp nguyên hàm này lên YAML/object graph có aliases/cycles** mà không thêm cơ chế nhận diện nodes đã thăm và edge budgets.

## 24. Python: tạo một boundary có hai mức bảo vệ

Kết hợp:

```python
def parse_small_business_payload(raw: bytes):
    data = parse_small_json(raw)
    validate_tree_budget(data)

    if not isinstance(data, dict):
        raise InvalidPayload("Expected JSON object")

    if set(data) != {"orderId", "items"}:
        raise InvalidPayload("Unexpected properties")

    if not isinstance(data["orderId"], str):
        raise InvalidPayload("Invalid order ID")

    if not isinstance(data["items"], list):
        raise InvalidPayload("Invalid items")

    if len(data["items"]) > 50:
        raise InvalidPayload("Too many order items")

    return data
```

Một request pipeline đúng:

```text
HTTP size cap
      |
      v
Bounded reader / decompressor
      |
      v
parse_small_json()
      |
      v
validate_tree_budget()
      |
      v
Exact schema/type checks
      |
      v
Authorization / transactional business logic
```

Đối với dữ liệu nhỏ, cách kết hợp byte cap rất hẹp + parser + post validation có thể hợp lý và dễ duy trì. Với payload lớn, depth/node limits cần **được enforce trước hoặc trong parser** bằng streaming/event parser hoặc library có native constraints.

## 25. Python pickle: không dùng với dữ liệu không tin cậy

`pickle` của Python là **native object serialization** có thể khôi phục objects theo các cơ chế rộng hơn JSON. Với dữ liệu từ người dùng hoặc nguồn không hoàn toàn đáng tin:

- **Không gọi `pickle.loads`/`pickle.load`** để chuyển dữ liệu ngoài thành objects.
- Không dựa vào `len(payload) <= MAX` để gọi pickle an toàn.
- Không xem một lớp validation sau deserialize là đủ; side effects có thể đã xảy ra trước đó.
- Chữ ký/MAC có thể xác thực integrity nếu key được bảo vệ, nhưng không tự giải quyết bug/DoS trong một định dạng phức tạp hoặc khả năng trusted producer bị xâm phạm.
- Chuyển sang schema-driven formats và typed DTO khi có thể.

Nếu hệ thống legacy buộc phải dùng native format từ nguồn có tính tin cậy cao, cần **tách trust boundary, process isolation, format/type policy và resource limits** theo threat model. Không có một hàm `safe_pickle_loads` phổ quát chỉ nhờ xóa một số classes.

**Resource budget không phải mitigation đầy đủ cho unsafe deserialization có khả năng thực thi code.**

## 26. Java Jackson: StreamReadConstraints cho JSON parser

Trong các phiên bản Jackson hiện đại hỗ trợ `StreamReadConstraints`, có thể cấu hình giới hạn cấu trúc **trong quá trình parser đọc JSON**.

Ví dụ minh họa:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(
        StreamReadConstraints.builder()
            .maxNestingDepth(24)
            .maxStringLength(4096)
            .maxNumberLength(48)
            .build()
    )
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
mapper.configure(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
    true
);

// raw phải được đọc từ body có byte limit chặt
// và giải nén có trần trước bước này.
OrderRequest dto = mapper.readValue(raw, OrderRequest.class);
```

Điểm cần hiểu:

1. Cài đặt constraints **trước khi parser hoạt động**.
2. `maxNestingDepth`, `maxStringLength`, `maxNumberLength` kiểm soát những chiều cụ thể của JSON tokenization theo Jackson version.
3. Chúng **không tự đặt giới hạn tổng số array elements, properties, object instances hay công việc business**.
4. DTO `OrderRequest` phải có schema validation riêng cho `items.size()`, field lengths và ranges.
5. `raw` phải được byte-cap từ transport; đoạn này không hiển thị HTTP reader.
6. Các Jackson versions có API/default limits khác nhau; phải pin/test version deployment.
7. Không dùng untrusted polymorphic type metadata để cho caller chọn arbitrary runtime class.

Một byte cap ở trước + parser constraints trong Jackson + DTO validation sau là ba lớp độc lập.

## 27. Java: ObjectInputFilter cho native serialization

Java native serialization (`ObjectInputStream`) có threat model nguy hiểm hơn JSON typed DTO. Nếu một hệ thống legacy còn dùng nó cho dữ liệu từ boundary không hoàn toàn tin cậy, `ObjectInputFilter` (JEP 290) cung cấp khả năng lọc theo **độ sâu, số references, số bytes, chiều dài arrays và classes**.

Ví dụ policy **minh họa, mặc định từ chối classes không được duyệt**:

```java
import java.io.ByteArrayInputStream;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;

public final class LegacyReader {
    public static Object decode(byte[] raw) throws Exception {
        if (raw == null || raw.length == 0 ||
            raw.length > 128_000) {
            throw new IllegalArgumentException("Invalid size");
        }

        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(raw))) {

            ObjectInputFilter filter = info -> {
                if (info.depth() > 20 ||
                    info.references() > 2000 ||
                    info.streamBytes() > 128_000 ||
                    info.arrayLength() > 1000) {
                    return ObjectInputFilter.Status.REJECTED;
                }

                Class<?> type = info.serialClass();
                if (type == null) {
                    return ObjectInputFilter.Status.UNDECIDED;
                }

                // SafeRecord phải là DTO do hệ thống sở hữu,
                // không có custom deserialization hooks.
                if (type == SafeRecord.class ||
                    type == String.class ||
                    type == SafeRecord[].class) {
                    return ObjectInputFilter.Status.ALLOWED;
                }

                return ObjectInputFilter.Status.REJECTED;
            };

            input.setObjectInputFilter(filter);
            Object value = input.readObject();

            if (!(value instanceof SafeRecord)) {
                throw new IllegalArgumentException("Unexpected type");
            }

            return value;
        }
    }
}
```

**Cảnh báo an toàn và tính đầy đủ:**

- `SafeRecord` là **DTO giả định**, không được định nghĩa trong snippet; ví dụ chỉ minh họa chỗ đặt filter.
- Filter chỉ thấy những callbacks mà implementation cung cấp; **không phải mọi `String` hay primitive value đều phát sinh callback class như bạn tưởng**.
- `streamBytes()` là thông tin do stream báo trong filter, **không thay trần actual raw input bytes**.
- Object graph chứa collections/arrays/primitive types khác sẽ cần thiết kế allowlist thực tế và tests.
- Một class được phép vẫn có thể có **custom hooks hoặc nguy cơ logic**; allowlist không tự tạo an toàn.
- Nhiều runtime components, streams và libraries có đường deserialization khác cần kiểm tra riêng.
- **Ưu tiên loại bỏ native object deserialization khỏi untrusted boundary**. Filter là lớp giảm tác động cho trường hợp bắt buộc, không phải giải pháp thay thế an toàn tuyệt đối.

## 28. Java ObjectInputFilter không thay lọc object graph business

Một bộ lọc Java native stream có thể giới hạn **các thuộc tính mà parser quan sát**. Nhưng sau `readObject()`, cần kiểm tra:

- Kiểu root có đúng DTO theo contract?
- Có danh sách con vượt số lượng nghiệp vụ cho phép?
- Có cyclic graph/reference bất thường?
- Có field chứa text quá dài hoặc số ngoài range?
- Có lazy initialization, hooks, custom `readObject` hoặc converter tốn tài nguyên?
- Root object có chứa một type được phép nhưng **phân quyền dữ liệu** không đúng?

Một object có thể vượt budget trong **traversal/render**, dù parser hoàn thành.

Ví dụ nếu `SafeRecord` gồm `items`, kiểm tra:

```java
SafeRecord record = (SafeRecord) value;

if (record.items() == null ||
    record.items().size() > 100) {
    throw new IllegalArgumentException(
        "Too many items"
    );
}
```

Đây là **post-parse validation**: cần kết hợp filters/byte cap/process isolation trước đó. Nếu các cấu trúc tùy ý vẫn được phép, chỉ duyệt chúng sau parse có thể khiến memory/CPU đã bị dùng quá mức.

**Không bỏ qua cảnh báo về native serialization chỉ vì giới hạn `maxdepth`/`maxrefs` đã cấu hình.** Giảm quyền và chuyển sang schema-driven serialization khi có thể.

## 29. Java Jackson: đếm streaming tokens trước khi xây DTO

Nếu nghiệp vụ yêu cầu giới hạn **tổng số tokens** ngoài các giới hạn depth/string/number, có thể thực hiện **một lượt preflight streaming** trên input nhỏ đã byte-cap:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.JsonFactory;

public static void checkTokenBudget(
        JsonFactory factory,
        byte[] raw,
        long maxTokens) throws Exception {

    try (JsonParser parser = factory.createParser(raw)) {
        long tokens = 0;

        JsonToken token;
        while ((token = parser.nextToken()) != null) {
            tokens++;

            if (tokens > maxTokens) {
                throw new IllegalArgumentException(
                    "Too many JSON tokens"
                );
            }
        }
    }
}
```

Trong ví dụ:

- Dùng **cùng `JsonFactory` đã đặt `StreamReadConstraints`** như phần trước.
- `raw` phải có byte limit từ upstream.
- Sau preflight, mới parse sang typed DTO bằng `ObjectMapper`; hai lượt parse có CPU cost, cần đo và phù hợp với payload nhỏ.
- Mỗi token không nhất thiết tương ứng một object instance; định nghĩa budget nhất quán.
- Có thể cần reject duplicate keys bằng parser setting phù hợp.
- Nếu payload lớn, ưu tiên **một lượt streaming parse + token/state counters + materialization có giới hạn**, không parse toàn bộ hai lần.
- Kiểm tra error handling và không fallback sang parser vô hạn khi preflight thất bại.

**Mục tiêu là chặn trước object allocation**, không phải thêm một traversal sau khi DTO được dựng xong.

## 30. Java: parse typed DTO vẫn cần schema chặt

Một DTO JSON có thể chứa một collection:

```java
public record OrderRequest(
    String orderId,
    java.util.List<LineItem> items
) {}

public record LineItem(
    String sku,
    int quantity
) {}
```

Sau Jackson mapping, một validator cần kiểm tra:

```java
public static void validate(OrderRequest order) {
    if (order == null ||
        order.orderId() == null ||
        order.orderId().length() > 64 ||
        order.items() == null ||
        order.items().size() > 100) {
        throw new IllegalArgumentException(
            "Order shape exceeds limits"
        );
    }

    for (LineItem item : order.items()) {
        if (item == null ||
            item.sku() == null ||
            item.sku().length() > 64 ||
            item.quantity() < 1 ||
            item.quantity() > 1000) {
            throw new IllegalArgumentException(
                "Invalid line item"
            );
        }
    }
}
```

Điểm cần nhớ:

- `List.size()` được kiểm tra sau mapping; để chặn **mảng quá lớn trước allocation**, cần token/event-level limits hoặc bounded input thực sự nhỏ.
- Nếu một order được phép có 100 items, tổng order trong một batch vẫn phải có quota.
- DTO không cho caller chọn arbitrary class; tránh bật polymorphic default typing rộng cho dữ liệu ngoài.
- Mọi field dùng để ghi DB, tạo email hoặc gọi API ngoài vẫn cần authorization và business limits.
- Với Java record/bean có custom setters/converters, review chi phí và side effects của các hooks này.

**Schema validation là điều kiện để dữ liệu tham gia nghiệp vụ; parser resource limits là điều kiện để schema validation có cơ hội chạy an toàn.**

## 31. .NET System.Text.Json: MaxDepth và byte cap

`System.Text.Json` có `JsonSerializerOptions.MaxDepth` và `JsonReaderOptions.MaxDepth` cho phép giới hạn nesting theo API.

Ví dụ C#:

```csharp
using System;
using System.Text.Json;

public static class SafeJson
{
    private const int MaxBytes = 64_000;

    private static readonly JsonSerializerOptions Options =
        new JsonSerializerOptions
        {
            MaxDepth = 24,
            PropertyNameCaseInsensitive = false
        };

    public static OrderRequest Decode(byte[] raw)
    {
        if (raw is null ||
            raw.Length == 0 ||
            raw.Length > MaxBytes)
        {
            throw new ArgumentException(
                "JSON byte budget exceeded"
            );
        }

        OrderRequest? result =
            JsonSerializer.Deserialize<OrderRequest>(
                raw, Options
            );

        if (result is null)
        {
            throw new ArgumentException(
                "Invalid JSON root"
            );
        }

        ValidateOrder(result);
        return result;
    }
}
```

`OrderRequest` và `ValidateOrder` là các thành phần DTO/business policy giả định. Điểm kỹ thuật:

- `MaxDepth` phải đặt **trước khi deserialize**.
- `raw.Length` là byte cap; nếu body từng được giải nén, giới hạn bytes phải áp lên **dữ liệu sau giải nén**.
- `MaxDepth` không giới hạn số item ở array nông, số properties hoặc độ dài string.
- `ValidateOrder` là hậu kiểm và không thay parser-internal limits.
- Cần kiểm soát polymorphic configuration và custom converters theo version/runtime.
- Không dùng unsafe legacy binary deserializers từ untrusted data chỉ vì hệ thống đang chạy .NET hiện đại.

Đối với API có stream lớn, xem xét `Utf8JsonReader`/streaming approach với budget counters, thay vì nạp một array khổng lồ vào memory.

## 32. .NET Utf8JsonReader: đếm tokens trong quá trình đọc

Một ví dụ concept-level với UTF-8 JSON bytes **đã được byte-cap**:

```csharp
using System;
using System.Text.Json;

public static void ValidateTokenBudget(
    ReadOnlySpan<byte> raw)
{
    var options = new JsonReaderOptions
    {
        MaxDepth = 24,
        CommentHandling = JsonCommentHandling.Disallow
    };

    var reader = new Utf8JsonReader(raw, options);
    int tokens = 0;

    while (reader.Read())
    {
        tokens++;

        if (tokens > 5_000)
        {
            throw new ArgumentException(
                "Too many JSON tokens"
            );
        }

        if (reader.TokenType == JsonTokenType.String &&
            reader.HasValueSequence)
        {
            // Khi dùng nhiều segments, đo độ dài từ
            // ValueSequence/reader API phù hợp.
        }
    }
}
```

Đây là một lượt **token preflight**, không phải code đầy đủ tính max-string bytes. Với payload gồm một span liên tục, `HasValueSequence` thường không phải nhánh chính. Thực tế cần kiểm tra `ValueSpan`, decoded length và string semantics theo API trước khi cấp phát string lớn.

Quan trọng:

1. `Utf8JsonReader` có depth limit.
2. Node/token count là budget bổ sung do ứng dụng đếm.
3. Độ dài raw bytes phải được giới hạn upstream.
4. Nếu parser nạp nguyên bytes trước, raw buffer đã tồn tại; cân nhắc streaming từ pipeline cho dữ liệu lớn.
5. Sau token preflight, vẫn cần type/schema validation và authorization.
6. Không áp “đã kiểm token” như cam kết toàn bộ business side effects bị giới hạn.

## 33. Node.js Express: body limit có ích nhưng chưa đủ

Trong Node.js, `JSON.parse` đồng bộ tạo object graph trong bộ nhớ. Một middleware phổ biến:

```javascript
const express = require("express");
const app = express();

app.use(express.json({
  limit: "64kb",
  strict: true,
  inflate: false
}));
```

Ý nghĩa:

- `limit` đặt trần body mà middleware cho phép đọc/parse, theo semantics của middleware/runtime.
- `strict: true` giúp yêu cầu JSON root là array/object ở middleware tương ứng; **không tự validate schema**.
- `inflate: false` từ chối compressed bodies ở middleware này nếu ứng dụng **không có yêu cầu nhận body nén**; nếu thật sự cần gzip, phải thiết kế trần decompressed bytes riêng.
- Middleware này không có một option chung `maxArrayLength`/`maxTotalNodes` cho mọi JSON structure.
- `JSON.parse` vẫn có thể tốn CPU/memory trước khi custom validation chạy.
- Limit thực tế còn phụ thuộc proxy, CDN và middleware khác.

**Không dùng `JSON.parse(req.rawBody)` ở route khác để bypass body-size middleware**, và không để một plugin tự parse nội dung không giới hạn.

## 34. Node.js: iterative post-parse budget checker

Với body nhỏ đã có byte cap từ middleware, có thể hạn chế graph trước nghiệp vụ:

```javascript
function validateJsonTreeBudget(root) {
  const stack = [{ value: root, depth: 1 }];
  let visited = 0;

  while (stack.length > 0) {
    const { value, depth } = stack.pop();
    visited++;

    if (visited > 2000 || depth > 24) {
      throw new Error("Structure limit exceeded");
    }

    if (typeof value === "string") {
      if ([...value].length > 4096) {
        throw new Error("String too long");
      }
      continue;
    }

    if (typeof value === "number") {
      if (!Number.isFinite(value)) {
        throw new Error("Invalid number");
      }
      continue;
    }

    if (Array.isArray(value)) {
      if (value.length > 100) {
        throw new Error("Too many array items");
      }

      for (const item of value) {
        stack.push({ value: item, depth: depth + 1 });
      }
      continue;
    }

    if (value !== null && typeof value === "object") {
      const entries = Object.entries(value);
      if (entries.length > 50) {
        throw new Error("Too many properties");
      }

      for (const [key, child] of entries) {
        if ([...key].length > 4096) {
          throw new Error("Property name too long");
        }

        stack.push({ value: child, depth: depth + 1 });
      }
    }
  }

  return root;
}
```

**Hạn chế phải ghi rõ:** `validateJsonTreeBudget` chạy **sau `JSON.parse`**. Nó không thể ngăn memory/cpu mà parser đã tiêu thụ. Kết hợp body cap rất hẹp và chọn **streaming token parser có limits khi đọc** cho payload lớn.

`JSON.parse` bình thường không tạo circular references từ JSON text, nên code không có `visited Set`. **Không dùng hàm này cho arbitrary JavaScript object graph có cycles** mà không bổ sung cycle/edge handling.

## 35. Node.js: nhận typed shape, không chuyển mọi object sang công việc

Một route chỉ xử lý request schema cụ thể:

```javascript
app.post("/api/orders/import", (req, res) => {
  try {
    const data = validateJsonTreeBudget(req.body);

    if (data === null ||
        typeof data !== "object" ||
        Array.isArray(data)) {
      return res.status(400).json({
        error: "INVALID_SHAPE"
      });
    }

    const keys = Object.keys(data);
    if (keys.length !== 2 ||
        !keys.includes("orderId") ||
        !keys.includes("items") ||
        typeof data.orderId !== "string" ||
        !Array.isArray(data.items) ||
        data.items.length > 50) {
      return res.status(400).json({
        error: "INVALID_SHAPE"
      });
    }

    // Còn phải validate từng item và authorization
    // trước khi tạo DB writes hoặc queue jobs.
    return res.status(202).json({
      status: "VALIDATED_SHAPE"
    });
  } catch {
    return res.status(400).json({
      error: "INVALID_PAYLOAD"
    });
  }
});
```

Đây là **minh họa shape validation**, không phải endpoint tạo order hoàn chỉnh. Không trả 202 cho nghiệp vụ chưa thực hiện nếu API contract yêu cầu khác; ví dụ dùng giá trị `VALIDATED_SHAPE` để nhấn mạnh bước demo.

Cần nhớ:

- JSON body parser có thể reject trước route → xử lý lỗi tập trung `413`/`400` theo middleware.
- Object shape hợp lệ chưa xác nhận tenant/order ownership.
- Không tự động enqueue hàng loạt tasks từ `items` nếu chưa có quota.
- Không pass toàn bộ `req.body` vào ORM/model constructors không kiểm soát.
- Nếu cần streaming large batch, thiết kế item-by-item handling với aggregate budget.

## 36. Binary formats: Protocol Buffers và MessagePack

Binary formats có thể tiết kiệm bytes, nhưng **tiết kiệm trên wire không đảm bảo số objects ít**.

Với Protocol Buffers, cần xem:

- Max message bytes ở transport và decoder.
- Nesting/recursion limits theo API/version.
- Repeated fields với số item cực lớn.
- Strings/bytes fields kích thước lớn.
- Unknown fields và cách runtime lưu/bỏ chúng.
- Maps và nested messages.
- Schema evolution và field cardinality.
- Decompression nếu message bị nén trước.

Với MessagePack/CBOR, cần xem:

- Max array/map length.
- Max string/bin/ext size.
- Nesting depth.
- Type extension hooks/custom decoders.
- Total bytes/nodes.
- Có cho references/object tags hoặc custom classes không.

Một số SDK có options tương ứng nhưng **tên API và mức bảo vệ khác theo phiên bản**. Chỉ bật một `maxMessageSize` ở gRPC **không tự chặn mọi nested/repeated structure** sau khi codec giải mã.

**Schema-driven binary format giảm một số rủi ro type construction nhưng vẫn cần resource budgets đa chiều**.

## 37. gRPC: giới hạn message size và tổng công việc

Một gRPC service có thể nhận một message protobuf được thiết kế hợp lệ. Tuy vậy:

```text
client
  |
  v
gRPC receive limit
  |
  v
Protobuf parse
  |
  v
repeated items / nested messages
  |
  v
N database writes / downstream RPC calls
```

Cần đặt:

1. Max inbound message bytes ở server.
2. Max decoded collections/records theo business policy.
3. Deadline và cancellation propagation.
4. Per-tenant concurrency/requests quotas.
5. Max downstream calls và batch sizes.
6. Idempotency và retry policy, tránh duplicate work.
7. Observability cho số records và parse latency.

**gRPC transport deadline không tự chứng minh đã hủy mọi CPU-bound work của application**. Nếu parser/converter không kiểm tra cancellation, job có thể tiếp tục chạy dù client đã timeout.

Cần test cả large repeated fields, deeply nested data và legitimate high-volume batches với streaming/server-side quotas.

## 38. Streaming deserialization: hạn chế trước khi materialize

Một streaming/event parser xử lý tokens theo dòng dữ liệu và có thể dừng trước khi dựng toàn bộ object graph:

```text
Byte-capped input stream
          |
          v
Streaming token reader
  + max depth
  + max tokens
  + max scalar bytes
  + max array/map entries
          |
          v
One record at a time
          |
          v
Schema/authorization
          |
          v
Bounded business processing
```

Các counter nên được cập nhật **trước khi cấp phát hoặc lưu node kế tiếp** nếu API cho phép.

Ví dụ pseudo-code:

```text
for token in parser:
    check_deadline()

    token_count += 1
    if token_count > MAX_TOKENS: reject()

    if token begins map or list:
        depth += 1
        if depth > MAX_DEPTH: reject()

    if token adds a collection element:
        current_collection_count += 1
        if current_collection_count > MAX_ITEMS: reject()

    if token contains scalar data:
        if scalar_bytes > MAX_SCALAR_BYTES: reject()

    if token ends map or list:
        depth -= 1
```

Đây là algorithm sketch. Implementation cần stack counters cho **từng container**, xử lý duplicate keys, null, arrays, Unicode/scalar representations và parser-specific events. Không tự giả định mọi thư viện streaming trả token trước khi allocate toàn bộ string.

## 39. Streaming không tự bảo đảm memory constant

Một ứng dụng có thể dùng `JsonParser`/`Utf8JsonReader` nhưng vẫn:

- Append mọi token vào một `List`.
- Gộp toàn bộ text vào `StringBuilder`.
- Giữ references tới mọi object đã đọc.
- Enqueue vô hạn công việc downstream.
- Ghi log nội dung đầy đủ.
- Đọc trước toàn file vào RAM.
- Deep copy mỗi record nhiều lần.
- Tạo per-item async tasks không giới hạn.

Khi đó parser API là streaming nhưng **pipeline vẫn memory-amplifying**.

Một thiết kế đúng cần đo:

- Max records đang giữ trong memory.
- Max per-record byte size.
- Max total records/batch.
- Size của queue/buffer giữa stages.
- Backpressure và tốc độ downstream.
- Timeout/cancellation.
- Transaction boundaries, partial failure và retry.

**Streaming là khả năng kỹ thuật; bounded pipeline là cam kết kiến trúc.**

## 40. JSON Lines / NDJSON: per-record và aggregate budgets

Với dữ liệu rất lớn, một số hệ thống dùng **JSON Lines/NDJSON** (mỗi dòng là một JSON value/record theo contract).

Điểm mạnh:

- Có thể giới hạn **bytes mỗi dòng/record**.
- Parse và validate từng record.
- Không cần dựng toàn batch trong RAM.
- Có thể dừng khi số records vượt trần.

Nhưng vẫn cần:

- Max total bytes cho toàn stream.
- Max number of records.
- Max single line bytes.
- Max nesting/objects per record.
- Max business work per batch.
- Rate limiting và backpressure.
- Quy định newline/encoding cụ thể.
- Idempotency/partial commit strategy.

Ví dụ:

```text
max_line_bytes       = 32 KiB
max_records          = 1,000
max_total_bytes      = 8 MiB
max_inflight_records = 8
```

Các con số chỉ minh họa. Một line 32 KiB không tự bảo đảm JSON parser có depth hạn chế; vẫn cần kiểm tra parse-time structure theo use case.

## 41. Parser timeout và cancellation: đừng nhầm deadline với dừng CPU

Một request có HTTP timeout 2 giây không nhất thiết khiến parser đang CPU-bound **dừng tại thời điểm đó**:

- Java `Thread.interrupt()` có thể không cắt được một đoạn parser/regex đồng bộ.
- JavaScript main event loop đang bị block có thể làm timers/Promise timeout chạy muộn.
- Python thread cancellation không có cơ chế phổ quát để buộc dừng một hàm C extension đang chạy.
- .NET `CancellationToken` chỉ có tác dụng khi thao tác tương ứng **kiểm tra cancellation**.
- Một reverse proxy trả 504 không đồng nghĩa backend worker đã ngừng parse.

Với input đối kháng có yêu cầu latency cứng:

1. Chọn parser/format ít khả năng amplification.
2. Đặt **parser-internal limits** để reject sớm.
3. Giới hạn raw/decompressed bytes.
4. Tách parse vào **worker process/container có quota** nếu cần.
5. Có khả năng kill worker an toàn khi vượt deadline.
6. Áp concurrency limits và process recycling có kiểm soát.
7. Có retry policy không tự khuếch đại thất bại.

**Không dùng một `Promise.race` rồi tuyên bố đã giới hạn CPU của `JSON.parse` đồng bộ.**

## 42. Concurrency và multi-tenant fairness

Ngay cả khi mỗi message có byte/nodes/depth limit, nhiều requests đồng thời có thể vượt tổng ngân sách.

Ví dụ:

```text
Một request: parse dùng 30 MiB tạm thời
100 requests đồng thời: có thể cần vài GiB
```

Con số chỉ minh họa; actual allocations tùy runtime. Cần thêm:

- Max concurrent parsers/process.
- Per-tenant in-flight jobs.
- Per-user/IP rate limiting khi phù hợp.
- Request admission control khi memory pressure cao.
- Queue length/buffer bounds.
- CPU/memory quota theo worker/tenant.
- Fair scheduling giữa workload lớn và nhỏ.
- Circuit breaker khi downstream không theo kịp.
- Số retries và exponential backoff có jitter.

Một khách hàng được phép gửi batch lớn không nên làm những tenant khác bị starvation.

**Per-request limit là cục bộ; service-level concurrency limit là bảo vệ tổng thể.**

## 43. Garbage collection và đỉnh bộ nhớ

Object graph có thể tiêu tốn memory cao hơn raw JSON nhiều lần do:

- Object headers/pointers và alignment.
- Dictionary/hash table capacity.
- Strings/UTF representation.
- Temporary parser buffers.
- Copies khi DTO mapping/validation.
- Object churn và garbage collection.
- Logs/caches/retries giữ references lâu.
- Một phần memory chưa được GC giải phóng ngay khi request kết thúc.

Đừng lập ngân sách RAM bằng công thức `heapBytes == inputBytes`.

Nên đo với các payload **đại diện và bounded**:

1. Raw input bytes.
2. Peak resident memory/heap.
3. Allocations per operation.
4. GC pause/time.
5. Parse latency P50/P95/P99.
6. Đồng thời số parse jobs.
7. Rejected payload resource cost.

**Một payload bị reject sau 10 giây và 2 GiB peak memory vẫn là phòng vệ thất bại**, dù API trả `400` cuối cùng.

## 44. Resource budgets trong custom converters và hooks

Không phải mọi chi phí nằm trong parser chính. Một deserializer có thể gọi:

- Custom field converter.
- Polymorphic type resolver.
- Object constructors/setters.
- Post-deserialization callbacks.
- Schema validation hooks.
- Date/time parsing hoặc locale conversion.
- Regex/normalization cho text.
- Remote lookups hoặc DB access (nên tránh ở parse stage).
- Decryption/decompression cho embedded fields.

Những callbacks này có thể tốn tài nguyên hoặc side effects trước business authorization.

Phòng vệ:

- Giảm custom hooks khi input ít tin cậy.
- Tách **parse data** khỏi **business enrichment**.
- Không thực hiện I/O trong constructors/deserialization callbacks.
- Giới hạn work per item và tổng số items.
- Cấm attacker-controlled polymorphic class selectors.
- Đặt deadlines/budgets bao trùm cả conversions.
- Review các API tự động gọi code khi object được dựng.

**“JSON không thực thi mã” không đồng nghĩa custom converter ứng dụng không thể thực hiện hành động nguy hiểm.** Đó là code của ứng dụng chạy trên dữ liệu vừa parse và cần giới hạn quyền.

## 45. Schema validation là rào chắn nghiệp vụ, không thay parse limits

Một JSON Schema hoặc DTO validator có thể xác định:

```text
items: max 50
orderId: maxLength 64
quantity: 1..1000
allow unknown properties: false
```

Nhưng nhiều validators chỉ được gọi **sau khi parser đã tạo object graph**.

Thiết kế nhiều lớp:

```text
raw byte cap
    |
    v
format-specific parse limits
    |
    v
typed DTO/schema validation
    |
    v
authorization
    |
    v
business work quota
```

Nếu JSON Schema validator hỗ trợ streaming trực tiếp, có thể kiểm tra một số constraints trong quá trình parse; phải hiểu chính xác implementation.

Đồng thời chú ý: một **schema quá phức tạp** với nhiều nhánh/refs/regex cũng có thể tiêu tốn CPU dù parser an toàn. Xem recursion, validation regex ReDoS và remote schema resolution nếu có.

## 46. Tại sao chỉ đếm nodes sau parse dễ sai với graphs?

Với JSON chuẩn, tree traversal sau parse là tương đối trực tiếp. Nhưng với YAML aliases hoặc object identity references:

```text
root:
  left  -> same node X
  right -> same node X
```

Đếm **unique objects** và **traversal visits** cho các câu hỏi khác nhau:

- Unique object count liên quan memory allocations.
- Edge/reference count liên quan các liên kết cần xử lý.
- Traversal visits liên quan CPU của algorithm downstream.
- Một cycle có thể làm recursive renderer chạy vô hạn nếu không có detection.

Một validator có `visited Set` có thể chỉ duyệt mỗi object một lần để tránh loop, nhưng nếu downstream flatten graph theo **mọi đường đi**, vẫn có thể khuếch đại. Cần quy định **graph semantics** hoặc reject cycles/alias structures ngoài contract.

Không dùng generic recursive walker không có cycle handling cho mọi format và coi đó là một “resource limit”.

## 47. Retry, idempotency và DLQ có thể khuếch đại tấn công

Một queue consumer có thể parse cùng payload lỗi nhiều lần:

```text
Poison message
      |
      v
Deserialize → timeout / OOM
      |
      v
Automatic retry
      |
      v
Deserialize lại
      |
      v
Retry storm / queue backlog
```

Phòng vệ:

- Phân biệt **permanent invalid input** với transient infrastructure errors.
- Không retry vô hạn khi payload vi phạm size/depth/schema.
- Thiết lập max attempts và dead-letter queue.
- Backoff/jitter cho lỗi tạm.
- Quotas theo producer/tenant.
- Khi cần lưu poison message để điều tra, giới hạn bytes/permissions và không parse tự động lặp.
- Idempotency cho downstream work khi retry sau partial failure.
- Alert dựa trên error class và resource usage, không dựa vào raw payload log.

**Một lần deserialize thất bại không nên biến thành hàng nghìn lượt deserialize thất bại khác** vì retry policy.

## 48. Error handling và thông tin quan sát

Các lỗi parser/resource có thể gồm:

- Input too large.
- Invalid compression.
- Depth limit exceeded.
- Number/string length exceeded.
- Invalid JSON/YAML/XML.
- Duplicate key.
- Unexpected object type.
- Quota/timeout.
- Conversion error.
- Memory pressure/worker terminated.

Ở HTTP API, tùy contract có thể dùng:

- `400`/`422` cho input không hợp lệ về syntax/schema.
- `413` cho payload vượt kích thước.
- `429` khi bị giới hạn tần suất/tenant quota.
- `503`/`Retry-After` cho overload tạm có kiểm soát.

Không có một status duy nhất bắt buộc cho mọi hệ thống; cần nhất quán và không tiết lộ parser internals.

Ví dụ response:

```json
{
  "error": {
    "code": "DESERIALIZATION_LIMIT_EXCEEDED",
    "message": "Dữ liệu vượt giới hạn xử lý cho phép.",
    "requestId": "opaque-request-id"
  }
}
```

Tránh phản chiếu raw payload, secret, filesystem paths, class names nhạy cảm hoặc stack trace ra response.

## 49. Logging và metrics: không tạo thêm resource bomb

Một payload bị reject đã quá lớn; đừng ghi nó nguyên vẹn vào logs:

```python
# Anti-pattern:
logger.error("Rejected payload: %s", raw_payload)
```

Tác hại:

- Copy thêm nhiều bytes.
- Tốn CPU/IO.
- Vượt log quotas.
- Lộ PII/secrets.
- Tạo log injection nếu có newline/control chars.
- Gây high-cardinality metrics nếu raw input là label.

Nên ghi **metadata có trần**:

```text
request_id
tenant_id (đã được cấp quyền xem log)
content_type
compressed_bytes
decompressed_bytes
max_depth_observed
tokens_observed
error_code
parse_elapsed_ms
worker_resource_budget_id
```

Không log raw token, cookie, credentials hoặc toàn bộ object graph. Với audit cần lưu bằng chứng, dùng encrypted/quarantined storage có permissions/retention và trần bytes phù hợp.

**Error handling phải nhẹ hơn thao tác bị chặn**, không phải vô tình parse/serialize payload thêm lần nữa để tạo log.

## 50. Unit test Python: byte cap, numbers và duplicate keys

Với `parse_small_json` ở phần 22:

```python
import pytest

def test_small_json_accepted():
    data = parse_small_json(
        b'{"orderId":"A1","items":[]}'
    )
    assert data["orderId"] == "A1"
    assert data["items"] == []

def test_duplicate_keys_rejected():
    with pytest.raises(InvalidPayload):
        parse_small_json(
            b'{"orderId":"A1","orderId":"A2"}'
        )

def test_overlong_integer_rejected():
    with pytest.raises(InvalidPayload):
        parse_small_json(
            b'{"quantity":123456789012345678901}'
        )

def test_nonfinite_constant_rejected():
    with pytest.raises(InvalidPayload):
        parse_small_json(b'{"number":NaN}')

def test_exponent_overflow_rejected():
    with pytest.raises(InvalidPayload):
        parse_small_json(b'{"number":1e999}')

def test_byte_cap_rejected_before_parse():
    with pytest.raises(InvalidPayload):
        parse_small_json(b"x" * 64_001)
```

Một lỗi trong ví dụ trên cần nhìn kỹ: `parse_small_json` hiện **không tự đổi mọi lỗi thành `InvalidPayload`**. Chẳng hạn `json.loads` có thể ném `ValueError` khác từ decoder/convert. Trong code production, nên chuẩn hóa lỗi parser theo API contract mà không bắt `Exception` rồi nuốt mọi tình huống OOM/bug.

**Test oracle phải gắn với exact exception/error code mà wrapper cam kết**, không viết `except Exception: pass` khiến test thành công vì bất kỳ lỗi nào.

## 51. Unit test Python: depth và collection budgets

Với `validate_tree_budget` từ phần 23:

```python
import pytest

def test_depth_budget_rejects_small_nested_data():
    data = 0

    for _ in range(26):
        data = [data]

    with pytest.raises(InvalidPayload):
        validate_tree_budget(
            data,
            max_depth=24
        )

def test_array_item_budget_rejects():
    values = list(range(101))

    with pytest.raises(InvalidPayload):
        validate_tree_budget(
            {"items": values},
            max_array_items=100
        )

def test_basic_shape_accepted():
    data = {
        "orderId": "O42",
        "items": [{"sku": "A1", "qty": 2}]
    }

    assert validate_tree_budget(data) is data
```

Các fixtures chỉ có 26 tầng và 101 items — đủ để xác nhận limit behavior, **không phải payload gây tải**.

Với JSON thật, nên test cả trước bước parse, ví dụ một body quá byte limit phải bị reject **mà không gọi decoder**. Sử dụng mock/spy để xác nhận ordering.

## 52. Java/Node/.NET: test parser configuration chứ không chỉ DTO

Một bộ test chung nên kiểm tra:

| Loại test | Mục tiêu |
|---|---|
| Parser config initialized | Depth/string/number constraints được áp trước parse |
| Body-size middleware | Request lớn bị dừng trước materialization |
| Compressed body policy | Không bị giải nén vô hạn |
| Deep nesting nhỏ | Parser reject theo max depth |
| Long string nhỏ | Parser/string budget reject |
| Repeated shallow array | Item/node cap hoạt động |
| Duplicate keys | Chính sách nhất quán giữa gateway và app |
| Polymorphic selector | Không gọi arbitrary class/converter |
| Native object graph | ObjectInputFilter/type allowlist hiệu lực |
| Parser error handling | Không có fallback parser không limits |
| Streaming mode | Không tích lũy mọi record |
| Timeout/cancellation | Worker thực sự dừng, không chỉ client timeout |
| Multi-tenant load | Tenant nhỏ vẫn được phục vụ trong quota |

Đặc biệt với Java Jackson, test phải dùng đúng `JsonFactory`/`ObjectMapper` được ứng dụng inject. Một test tạo factory an toàn riêng trong unit nhưng controller lại dùng default mapper là **false confidence**.

Với .NET, kiểm tra options của `JsonSerializer`/`Utf8JsonReader` ở mỗi endpoint. Với Node, kiểm tra tất cả routes, kể cả plugins/raw-body/GraphQL/WebSocket handlers.

## 53. Ma trận positive/negative tests cho deserialize limits

| Fixture | Kỳ vọng | Giới hạn liên quan |
|---|---|---|
| JSON object nhỏ hợp lệ | Accepted | Positive control |
| JSON primitive ngoài contract | Reject | Schema/root type |
| Invalid UTF-8 | Reject | Decoder |
| Missing required field | Reject | Schema |
| Duplicate key | Reject theo policy | Parser semantics |
| Raw bytes vượt trần 1 byte | Reject trước parse | Input bytes |
| Compressed nhỏ, output vượt trần 1 byte | Reject trước JSON parse | Decompressed bytes |
| JSON depth vượt trần 1 | Reject | Depth |
| Array 101 items, limit 100 | Reject | Collection cardinality |
| Object 51 keys, limit 50 | Reject | Map properties |
| String dài hơn quota | Reject | Scalar bytes/chars |
| Integer literal quá dài | Reject | Numeric parser |
| Exponent tạo non-finite value | Reject | Numeric semantic range |
| XML có DTD dù schema không cần | Reject | DTD/entity policy |
| YAML alias graph có cycle | Reject hoặc bounded traversal | Graph references |
| Archive quá nhiều entries | Reject | Archive aggregate |
| File ID không thuộc tenant | Reject | Authorization |
| Một item sinh quá nhiều jobs | Reject | Business work |
| Queue poison message | DLQ sau bounded attempts | Retries |
| Nhiều requests nhỏ đồng thời | Fair scheduling | Concurrency |
| Cancel job đang parse | Stop theo engine/process contract | Deadline |
| Runtime/library nâng phiên bản | Regression suite PASS | Configuration drift |

Negative fixtures nên **nhỏ nhất đủ kích hoạt giới hạn**; không tạo nhiều tầng/GB data để thử trên máy chung.

## 54. Property-based testing và fuzz có ngân sách

Property-based tests hữu ích để kiểm tra kết hợp nhiều loại structure, nhưng **fuzzer tự nó có thể tạo DoS** nếu không được giới hạn.

Chọn:

- Random seed cố định khi tái hiện case.
- Max input bytes cực nhỏ cho unit.
- Max nesting khoảng ngưỡng chính sách + 1.
- Max object keys/array items khoảng ngưỡng + 1.
- Max test cases và per-case runtime.
- Không bật giải nén/deserialize native untrusted formats ngoài sandbox.
- Không ghi raw cases nhạy cảm vào log.
- Shrink failing case thành fixture nhỏ.
- Differential tests khi nhiều lớp parser khác nhau (gateway + app).

Properties:

```text
If input exceeds an enforced preparse byte limit:
  parser invocation count == 0

If parser accepts a document:
  all observed parser-level limits hold
  schema and auth checks pass before side effects
  business work count stays within quota

If input is rejected:
  no partial persistent state remains
  no unbounded retries are scheduled
  memory/CPU remain within worker budget
  response/logs disclose no raw payload
```

**Performance fuzzing phải chạy trong môi trường cô lập với quota và deadline thực sự hiệu lực.** Đừng hướng test tới production hoặc shared database.

## 55. Kiểm thử hiệu năng không dùng “deserialization bomb”

Để đánh giá cải thiện:

1. Chọn input đại diện từ **dữ liệu hợp lệ đã ẩn thông tin** hoặc fixture tổng hợp nhỏ.
2. Xác định các ranh giới budget (ví dụ 32 KiB, 64 KiB; depth 23–25).
3. Dùng cả positive và negative test.
4. Chạy trong isolated process với CPU/memory cap.
5. Đo peak memory, parse duration, allocations và GC.
6. Đo trường hợp reject: **nó phải fail sớm và nhẹ**.
7. Tách thời gian body read, decompression, parse, DTO validation và business stage.
8. Kiểm tra concurrency thay vì chỉ một request.
9. Dừng khi một test đạt trần; không tăng payload tiếp.
10. Kiểm tra lại semantics và side effects, không chỉ benchmark.

Ví dụ chỉ cần tạo một array có **101 items khi quota là 100** để chứng minh parser/validator enforce đúng limit. Không cần tạo một array hàng triệu items.

Một test “request trả `413`” chưa đủ: cần biết **parser đã được gọi trước đó chưa**, memory/CPU có tăng bất thường không và worker có thực sự giải phóng tài nguyên không.

## 56. Kiểm tra giới hạn ở đúng stage

Một lỗi rất thường gặp:

```text
Incoming bytes
    |
    v
Deserialize full object graph
    |
    v
if len(items) > 100: reject
```

Nếu array gồm rất nhiều items, câu lệnh kiểm tra đã đến **sau** cấp phát.

So sánh:

| Quy tắc | Enforce muộn | Enforce sớm |
|---|---|---|
| Raw bytes | `len(full_body)` sau đọc vô hạn | Bounded reader/edge limit |
| Decompressed bytes | `len(gzip.decompress(...))` | Bounded decompressor output |
| Nesting | Recursive walk sau load | Parser max depth |
| Scalar size | `len(field)` sau tạo string | Parser scalar length limit |
| Node count | Walk DTO sau materialization | Event/token counter |
| Array items | `len(dto.items)` | Streaming collection counter |
| Object type | Check class sau native deserialize | Tránh native format/type filter trước read |
| Business work | Count DB writes sau commit | Authorization + per-batch quota trước effects |

Post-parse validation vẫn cần cho schema/logic. **Nó không thể thay công cụ chặn thứ mà parser đã tiêu thụ.**

## 57. Content-Type và parser dispatch

Một API hỗ trợ JSON, XML và YAML có thể chọn parser theo `Content-Type`. Nhưng:

- Client có thể khai báo sai MIME type.
- Một số framework sniff content nếu không cấu hình.
- Một endpoint có thể route `application/octet-stream` sang native deserializer không an toàn.
- Parser tương ứng có limits/defaults khác nhau.
- XML có DTD, YAML có aliases, JSON có deep arrays.
- Một custom “auto detect” có thể thử **nhiều parsers liên tiếp**, nhân chi phí.

Phòng vệ:

1. Chỉ cho phép formats mà endpoint thực sự cần.
2. Gắn parser cố định theo **API contract**, không cho caller tùy chọn arbitrary deserializer.
3. Chặn unsupported MIME types trước khi đọc/parse toàn body khi khả thi.
4. Có byte/decompressed limits chung và parser-specific limits.
5. Không fallback qua native object format khi JSON parse lỗi.
6. Giữ lỗi chung và audit parser choice, không phản chiếu raw payload.

**Không cho một field như `format=pickle` hoặc `typeName=...` từ client chọn arbitrary runtime deserializer.**

## 58. Business amplification sau deserialize

Một request hợp lệ về JSON schema có thể chứa:

```json
{
  "campaignId": "C1",
  "recipients": ["user1@example.test", "user2@example.test"]
}
```

Nếu service cứ mỗi recipient tạo email/DB transaction/API call, cần giới hạn **số công việc được phép**, không chỉ khả năng parse.

Một mảng 100 recipients có thể vượt policy nếu user chỉ được gửi tới 5 người hoặc không có quyền campaign.

Áp:

- Authorization cho action/tenant/recipient.
- Max items per request và per day.
- Quotas cho số outbound calls.
- Batch size và concurrency control.
- Idempotency để tránh gửi lại khi retry.
- Input validation và duplicate detection.
- Transaction boundaries nếu import.
- Audit counts, không log toàn danh sách nhạy cảm.

**Một object graph nằm trong parser resource limits vẫn có thể gây DoS/abuse ở downstream** nếu business workload không được kiểm soát.

## 59. Case study: webhook nén để import sản phẩm

### Bối cảnh

Một dịch vụ nhận webhook JSON nén từ đối tác, giải nén, map sang DTO và cập nhật catalog:

```text
Partner webhook
      |
      v
HTTP handler
      |
      v
gzip.decompress toàn bộ
      |
      v
JSON.parse / DTO mapping
      |
      v
for each product: DB update
```

Lúc đầu hệ thống chỉ có giới hạn `Content-Length` ở reverse proxy và `items.length <= 100` sau khi parse.

### Nguyên nhân

1. Không giới hạn **decompressed bytes**.
2. Không giới hạn JSON depth/token count ở parser.
3. Một collection có thể đã được materialize trước khi kiểm tra số items.
4. Thư viện/converter có thể tạo nhiều temporary allocations.
5. Worker chạy cùng process API chính, không có concurrency budget riêng.
6. Retry webhook có thể tạo lại công việc sau timeout.
7. Một payload lỗi được ghi đầy đủ vào log và làm tăng memory/I/O.
8. Chưa có aggregate business budget cho DB writes.

### Thiết kế cải thiện

```text
Authentication / webhook signature
            |
            v
Bounded compressed byte reader
            |
            v
Streaming decompression:
  cap absolute output bytes
            |
            v
JSON parser:
  max depth / scalar size / tokens
            |
            v
Typed DTO + exact schema
            |
            v
Product/tenant authorization
            |
            v
Max item/DB write count
            |
            v
Bounded worker pool + idempotency
            |
            v
Transaction / audit / response
```

### Test hồi quy

| Test | Kỳ vọng |
|---|---|
| Webhook hợp lệ nhỏ | Import đúng |
| Sai signature | Reject trước parsing sâu nếu có thể |
| Compressed input vượt trần | Reject |
| Output giải nén vượt trần | Reject trước JSON parse |
| Nesting depth vượt 1 | Parser reject |
| Mảng sản phẩm vượt item quota | Reject không ghi DB |
| Duplicate product IDs | Xử lý theo business contract |
| Unknown JSON properties | Reject nếu schema nghiêm |
| Payload có số lớn | Reject numeric range/lexical cap |
| 100 webhook concurrent | Worker giữ quota/fairness |
| Job cancel/timeout | Không tiếp tục tốn CPU vô hạn |
| Provider retry cùng event | Idempotency tránh duplicate effects |
| Error log | Chỉ ghi metadata bounded |

### Bài học

**Kích thước nhỏ trên wire không bảo đảm chi phí nhỏ khi deserialize, và parse thành công không bảo đảm công việc nghiệp vụ nằm trong quyền.** Cần ngân sách ở mọi bước và kiểm tra **thứ tự áp dụng limits**.

## 60. Những hiểu nhầm thường gặp

### “Giới hạn Content-Length là đã an toàn”

Không. Body có thể được truyền theo cách khác, giải nén thành dữ liệu lớn, rồi tạo nhiều objects hơn raw bytes.

### “Đặt max depth là ngăn mọi memory DoS”

Không. Một array nông nhưng chứa rất nhiều items vẫn có thể làm memory tăng mạnh.

### “Schema validator maxItems=100 ngăn parser cấp phát hơn 100 items”

Không mặc nhiên. Nếu schema validation chạy **sau deserialization**, parser đã có thể cấp phát array lớn.

### “JSON không thực thi code nên không thể là lỗ hổng DoS”

Sai. JSON arrays, strings, nesting, numeric parsing và business amplification có thể gây CPU/memory exhaustion.

### “YAML safe_load chặn mọi YAML bomb”

Không. Safe loader giảm khả năng tạo đối tượng nguy hiểm theo policy của nó; aliases/cycles/resource limits là vấn đề riêng.

### “Network bị chặn thì XML entity expansion không còn nguy hiểm”

Sai. Internal XML entities có thể khuếch đại mà không cần truy cập network.

### “Dùng stream parser thì memory luôn O(1)”

Không. Application vẫn có thể tích lũy toàn bộ tokens/objects hoặc tạo queue vô hạn.

### “Timeout ở HTTP client khiến parser dừng”

Không chắc. Backend có thể tiếp tục chạy; cần cancellation hoặc isolation thực sự hiệu lực.

### “Java ObjectInputFilter đã có maxdepth nên có thể nhận pickle hoặc Java stream từ Internet”

Không. Các native deserializers có nguy cơ code execution/hook riêng; filter không biến mọi format thành an toàn.

### “Một lỗi 400/413 chứng minh không có amplification”

Không. Cần biết bao nhiêu CPU/RAM đã tiêu tốn **trước khi trả lỗi**.

### “Input bytes nhỏ thì không cần giới hạn concurrency”

Sai. Nhiều request nhỏ đồng thời vẫn có thể làm nghẽn worker, queue hoặc downstream.

### “Dữ liệu từ DB/cache luôn đáng tin”

Sai. Dữ liệu đã lưu có thể bắt nguồn từ input chưa tin cậy và gây **second-order deserialization** khi đọc lại.

### “Bật một flag secure processing đủ cho mọi parser”

Không. JSON, XML, YAML, Protobuf và native objects có semantics và limits khác nhau.

### “Chỉ cần reject payload lớn, còn retry vô hạn không sao”

Sai. Poison messages có thể khuếch đại CPU qua retry storm dù mỗi lần đều bị reject.

## 61. Checklist triển khai Resource limit khi deserialize

- [ ] Xác định tất cả nguồn serialized data: HTTP, upload, queue, cache, DB, object storage và webhook.
- [ ] Đã xác định format/parser/version được dùng ở từng entrypoint.
- [ ] Không cho client chọn arbitrary native deserializer hoặc runtime type.
- [ ] Với untrusted data, ưu tiên typed/schema-driven formats thay native object streams.
- [ ] Request/message reader đếm **actual bytes**, không chỉ tin `Content-Length`.
- [ ] Có trần compressed bytes nếu nhận dữ liệu nén.
- [ ] Decompressor có **absolute output byte cap trong khi giải nén**.
- [ ] Nested archives có cumulative bytes/entries/depth limits.
- [ ] Parser có max nesting depth khi API hỗ trợ.
- [ ] Có max total nodes/tokens nếu workload yêu cầu.
- [ ] Có max strings/scalar bytes và numeric literal lengths.
- [ ] Có max array items/map properties/repeated fields.
- [ ] Có chính sách duplicate keys và parser consistency giữa gateway/app.
- [ ] Với YAML, có alias/reference/cycle policy và graph traversal an toàn.
- [ ] Với XML, reject DTD/entities không cần và giới hạn expansion.
- [ ] Với Java native streams, tránh dùng với untrusted input; nếu legacy cần filters/type allowlist và isolation.
- [ ] Với Jackson, `StreamReadConstraints` được dùng đúng `JsonFactory` của route.
- [ ] Với .NET, `MaxDepth`/reader constraints được cấu hình trước parse.
- [ ] Với Node, body middleware có limit, không có raw `JSON.parse` bypass.
- [ ] Không coi post-parse validation là thay thế parser-level budgets.
- [ ] Có schema/DTO validation và type/range checks sau parser.
- [ ] Custom converters/hooks không thực hiện I/O ngoài ý định hoặc work vô hạn.
- [ ] Có authorization và budget cho business side effects sau parse.
- [ ] Streaming pipeline không giữ mọi item trong memory.
- [ ] Có parse cancellation hoặc worker process có thể được dừng khi quá hạn.
- [ ] Có memory/CPU limits và concurrent parser quotas theo node/tenant.
- [ ] Queue retries có max attempts/DLQ; không retry vô hạn poison message.
- [ ] Error responses không phản chiếu raw data/class names/stack trace.
- [ ] Logging/metrics bounded, không tạo high-cardinality labels từ payload.
- [ ] Test positive control: payload hợp lệ nhỏ được xử lý đúng.
- [ ] Test byte/decompressed depth/string/number/item/token thresholds ±1.
- [ ] Test actual parser invocation không xảy ra khi preparse limit bị vi phạm.
- [ ] Test denied input không tạo DB writes/emails/queue events.
- [ ] Test queue retry/idempotency và multi-tenant fairness.
- [ ] Test performance bounded, không dùng payload bomb trên host chung.
- [ ] Có regression tests khi nâng runtime, parser, proxy hoặc serializer.
- [ ] Có dashboards về parse errors, rejection latency, memory peak và concurrency.

## 62. Liên hệ với các nhóm injection khác

Resource limit khi deserialize là một ví dụ về việc **dữ liệu ít tin cậy có thể làm interpreter tiêu thụ tài nguyên hoặc vượt quyền**, kể cả khi parser không thực thi command.

| Nhóm | Sink/parser | Biện pháp cốt lõi |
|---|---|---|
| **Deserialization resource DoS** | JSON/YAML/XML/binary/native decoder | Byte/depth/node/reference/CPU limits, isolation |
| **Unsafe object deserialization** | Native object rehydration | Tránh untrusted native formats, type allowlist, privilege reduction |
| **XML entity expansion/XXE** | XML DTD/entity processor | Reject DTD, disable external resolution, expansion caps |
| **YAML alias amplification** | YAML graph construction | Alias/reference policy, graph limits |
| **Regex ReDoS** | Regex matcher/validator | Simplify ambiguous patterns, bounded input, engine policy |
| **SQL injection** | Database SQL parser | Prepared statements/parameter binding |
| **NoSQL injection** | Query operator structure | Schema/DSL allowlists |
| **OS command/argument injection** | Shell/CLI parser | Fixed executable/argv, operand validation |
| **LDAP/XPath injection** | LDAP/XML query grammars | Field binding, context-specific escaping |
| **Template injection/SSTI** | Template source compiler | Trusted templates, data binding |
| **XSS/HTML injection** | Browser/HTML interpreter | Contextual output encoding, safe DOM APIs |
| **Header/CRLF injection** | HTTP/email metadata grammar | Structured header APIs, field validation |
| **CSV formula injection** | Spreadsheet formula parser | Formula-safe export policy |
| **Prompt injection** | LLM/agent/tool workflow | Instruction/data separation, authorized tools |

Một JSON request có thể nằm dưới parser limits nhưng vẫn chứa string bị ghép vào SQL query, HTML page hoặc shell command. **Deserialization limits chỉ bảo vệ ngân sách xử lý; data vẫn cần validation và encoding/binding theo từng sink sau đó.**

## 63. Tổng kết

**Resource limit khi deserialize** là cách bảo đảm một message từ nguồn ít tin cậy không thể ép service dùng **bytes, CPU, RAM, stack, references hoặc số lượng công việc** ngoài ngân sách — trước, trong hoặc sau khi chuyển serialized data thành object graph.

Ba nguyên tắc quan trọng nhất:

1. **Giới hạn đúng stage:** đọc bytes có trần; giải nén có trần output; parser có giới hạn depth/tokens/scalars/collections; business logic có hạn mức items/side effects. Kiểm tra sau parse không thể xóa allocations đã xảy ra trước đó.
2. **Hiểu đúng format và engine:** JSON, YAML aliases, XML entities, Protobuf/MessagePack và Java/Python native serialization có những cơ chế amplification và quyền khác nhau; không tồn tại một flag chung bảo vệ mọi trường hợp.
3. **Giới hạn theo tổng hệ thống:** timeout phải thực sự dừng công việc, worker có CPU/memory quotas, concurrency và retries hữu hạn, logs nhẹ và tests dùng fixtures nhỏ để xác nhận rejection xảy ra sớm.

Một pipeline tốt không chỉ trả về lỗi khi thấy input bất thường; nó phải **thất bại đủ sớm, đủ nhẹ, không tạo side effects và không làm người dùng khác mất khả năng phục vụ**. Đây là cách đưa resource limits thành một phần thiết kế phòng ngừa injection và deserialization có kiểm soát.


