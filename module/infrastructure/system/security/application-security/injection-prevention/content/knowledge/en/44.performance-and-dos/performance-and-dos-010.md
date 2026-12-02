# Memory budget: thiết kế ngân sách bộ nhớ để ngăn resource-exhaustion DoS trong phòng vệ injection

> **Chương:** Performance và DoS  
> **Bài học:** Memory budget  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — phòng ngừa injection khi dữ liệu không tin cậy bị diễn giải thành truy vấn, lệnh hoặc cú pháp thực thi. Nội dung liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng parameterization, output encoding, giới hạn tài nguyên, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **input size limit**, **decoded size limit**, **in-memory representation limit**, **per-operation memory budget** và **process/pod memory limit**.
2. Giải thích vì sao một input nhỏ vẫn có thể gây DoS do giải nén, XML entity expansion, JSON nesting, GraphQL alias fan-out, template expansion, regex hoặc database result fan-out.
3. Lập ngân sách bộ nhớ có xét **baseline**, runtime overhead, headroom, concurrent requests/jobs và lượng bộ nhớ của từng stage.
4. Đặt limits **trước khi cấp phát hoặc tạo dữ liệu lớn**, không đợi đến OOM rồi mới xử lý.
5. Dùng streaming, backpressure, admission control, bounded queue, pagination và cancellation đúng semantics.
6. Hiểu sự khác biệt giữa heap, RSS, native/off-heap buffers, cgroups và giới hạn của JVM, Node.js, Python, Go, .NET.
7. Viết kiểm tra an toàn cho các trường hợp body quá lớn, nesting quá sâu, query trả quá nhiều rows, file giải nén lớn hoặc worker fan-out.
8. Theo dõi memory saturation, OOM events, GC, queue depth, parse rejects và endpoint-level amplification.
9. Thiết kế phản hồi khi vượt giới hạn vừa **fail closed** đối với protected actions vừa tránh retry storm.
10. Chuyển các bài học từ sự cố DoS/resource exhaustion thành budgets có owner, tests và quy trình rollout.

## 1. Memory budget là gì?

**Memory budget (ngân sách bộ nhớ)** là giới hạn tài nguyên bộ nhớ mà một thao tác hoặc nhóm thao tác được phép tiêu thụ, kèm cơ chế **dự đoán, đo, thực thi và ứng phó** khi chạm giới hạn.

Một thiết kế có thể quy định:

- Một HTTP request chỉ được nhận lượng bytes tối đa được xác định.
- Sau giải nén, decoded payload không được vượt giới hạn riêng.
- Một JSON/XML document không được tạo quá nhiều nodes hoặc nesting levels.
- Một query không được materialize toàn bộ hàng triệu rows trong RAM.
- Một conversion worker có cgroup limit và chỉ chạy số jobs đồng thời đã tính toán.
- Toàn bộ service giữ headroom cho GC, buffers, threads, logging và traffic burst.

Điểm quan trọng: **memory budget là một ràng buộc đo và enforce được**, không phải câu khẩu hiệu “xử lý dữ liệu hợp lý”.

## 2. Mối liên hệ với injection prevention

Injection thường được mô tả là **dữ liệu bị biến thành cú pháp**. Nhưng ngay cả khi không lấy được dữ liệu ngoài quyền, một input có thể kích hoạt quá trình xử lý tốn bộ nhớ:

```text
Untrusted bytes / structured input
     |
     v
Decompress / decode / deserialize
     |
     v
Parse and construct objects / AST
     |
     v
Evaluate query / regex / template / graph
     |
     v
Materialize response / render / tool output
     |
     v
Shared memory, CPU, queues and downstream systems
```

Các ví dụ:

- **SQL/NoSQL:** query an toàn về cú pháp nhưng trả tập kết quả khổng lồ, ORM giữ toàn bộ trong RAM.
- **XML/XXE:** entity expansion hoặc parser tree tiêu thụ bộ nhớ trước khi validation hoàn tất.
- **Template:** recursion hoặc output expansion tạo chuỗi rất lớn, dù engine sandboxed.
- **Regex:** pattern backtracking có thể chủ yếu tốn CPU, nhưng input buffers, captures và retries cũng làm tăng memory pressure.
- **Prompt/tool:** nội dung dài, nhiều retrieved chunks, tool responses và conversation history tạo token/cache/buffer amplification.
- **OS command:** một subprocess xuất stdout/stderr không giới hạn bị parent gom toàn bộ vào memory.

**Ngăn data→code là phòng vệ trực tiếp; memory budget là lớp giới hạn mức tiêu thụ khi parser/evaluator vẫn phải xử lý dữ liệu ít tin cậy.**

## 3. Threat model: ai kiểm soát điều gì?

Trước khi chọn con số limit, xác định:

| Yếu tố | Câu hỏi |
|---|---|
| Actor | Anonymous, authenticated user, partner, background producer hay compromised service? |
| Source | HTTP body, multipart, archive, file, WebSocket, GraphQL, queue, DB stored content, tool output? |
| Transform | Giải nén, UTF-8 decode, JSON/XML parse, object mapping, template rendering, query execution? |
| Memory sink | Heap object graph, native buffer, temp storage cache, DB result array, process output? |
| Concurrency | Có bao nhiêu request/jobs/chunks cùng resident? |
| Authority | Một request có thể chọn resource/action dẫn đến fan-out bao nhiêu? |
| Control | Body cap, parser depth, per-tenant quota, semaphore, cgroup, timeout, abort? |
| Observable result | Reject, cancellation, 429/413/422/503, OOM/restart, partial side effects? |

Một file upload nhỏ không nhất thiết ít rủi ro nếu chứa archive nén hoặc biểu thức parser làm phình representation.

## 4. Các loại memory cần phân biệt

- **Wire bytes:** bytes nhận trên mạng trước khi decode/decompress.
- **Decoded bytes:** dữ liệu sau decompression, character decoding hoặc base64.
- **Logical payload size:** số ký tự, số phần tử, node/record trong nội dung.
- **Heap allocations:** objects, arrays, strings, maps, parser AST.
- **Native/off-heap memory:** buffers, native libraries, image decoders, TLS, mmap, JVM direct buffers.
- **Resident Set Size (RSS):** bộ nhớ vật lý resident của process; có đặc điểm theo OS/runtime.
- **Cgroup accounted memory:** bộ nhớ được tính cho container/cgroup, có thể gồm page cache hoặc các thành phần không trùng với heap.
- **Peak live set:** lượng dữ liệu thực sự còn cần giữ trong một giai đoạn.
- **Peak allocated/resident footprint:** đỉnh thực tế quan trọng đối với OOM.

**Giới hạn một biến `maxBodyBytes` không tương đương giới hạn heap/RSS**. Một chuỗi 100 KiB có thể tạo nhiều object và bản sao khi parse/transform.

## 5. Công thức lập ngân sách cơ bản

Với giả định các thành phần được tính **không trùng lặp**, một mô hình đơn giản:

\[
M_{\text{available}}
= M_{\text{limit}}
- M_{\text{baseline}}
- M_{\text{runtime reserve}}
- M_{\text{headroom}}
\]

Giới hạn bộ nhớ thêm cho mỗi operation đồng thời:

\[
B_{\text{operation}}
\leq \frac{M_{\text{available}}}{C_{\text{peak}}}
\]

Trong đó:

- `M_limit`: memory cap của process/container/pod theo mô hình triển khai.
- `M_baseline`: mức resident khi tải nền, không có workload được xét.
- `M_runtime reserve`: phần dành cho native buffers/GC/threads/runtime variability **chưa có trong baseline**.
- `M_headroom`: phần dự phòng cho spikes và telemetry.
- `C_peak`: concurrency có thể đạt tại điểm tạo memory peak.

Đây là **phương pháp ước lượng**, không phải phương trình chính xác cho mọi garbage collector hay allocator. Cần kiểm bằng peak RSS/cgroup memory dưới tải.

## 6. Ví dụ tính ngân sách cho một API

Giả định **minh họa**:

| Thành phần | Mức dự kiến |
|---|---:|
| Container hard limit | 512 MiB |
| Process baseline thực đo | 160 MiB |
| Runtime/native reserve bổ sung | 96 MiB |
| Operational headroom | 64 MiB |
| Còn lại cho request allocations | 192 MiB |
| Peak concurrent heavy requests | 8 |
| Ngân sách trung bình mỗi request | 24 MiB |

Tính:

\[
512 - 160 - 96 - 64 = 192\text{ MiB}
\]

\[
192 / 8 = 24\text{ MiB/request}
\]

Lưu ý:

1. Các số là **giả định**, không nên dùng nguyên cho production.
2. `baseline` và `runtime reserve` phải không double-count; nếu chưa phân tách được, dùng số đo peak + safety headroom.
3. Cần tính cả sidecars trong **phạm vi quota phù hợp**; Kubernetes pod/container boundaries có semantics riêng.
4. Một request có thể dùng nhiều hơn 24 MiB nếu có admission control riêng hoặc những requests khác nhẹ, nhưng **không thể dựa vào may mắn** khi 8 requests đều là heavy.
5. Runtime GC hoặc allocator fragmentation làm peak cao hơn tổng live objects.

## 7. Đỉnh bộ nhớ ở các giai đoạn xử lý

Một request 4 MiB có thể tồn tại nhiều phiên bản:

```text
HTTP raw buffer           4 MiB
Decompressed body        12 MiB
Decoded strings           variable
Parsed JSON objects       variable
Validated DTO             additional copy?
Query result array        10 MiB
Serialized output         8 MiB
Logging/tracing buffers   variable
```

Không nên cộng các mức một cách mù quáng: một số allocations **chồng thời gian**; các phiên bản khác có thể được release trước khi stage kế tiếp bắt đầu. Memory budget cần đánh giá **peak concurrent live allocations**, không chỉ tổng kích thước input.

Chọn streaming, zero/low-copy khi có thể, nhưng phải đo ownership và lifetime của buffers. Một API “streaming” vẫn có thể buffering toàn bộ ở middleware trước đó.

## 8. Ngân sách đa tầng: mỗi tầng chặn kiểu tăng trưởng khác

| Lớp | Budget mẫu | Mối đe dọa chính |
|---|---|---|
| CDN/gateway | HTTP header/body wire limits | Oversized ingress |
| Decompression | Decoded bytes và ratio | Compression expansion |
| JSON/XML parser | Depth/nodes/tokens/string length | Parser/object expansion |
| Domain DTO | Field count/array length | Large valid structures |
| Query engine | Rows/bytes/time/concurrency | Large materialization |
| Template/regex | Output steps/time/size | Recursive/unbounded evaluation |
| Tool/subprocess | stdout bytes/RSS/time | Untrusted tool output |
| Queue/worker | In-flight jobs/prefetch | Resident backlog |
| Container/cgroup | Memory hard cap | Last-resort process protection |
| Tenant/account | Concurrent expensive operations | Fairness và abuse |

Một **hard OOM cap** ở cgroup là vòng ngoài, không thay các guards ở tầng bên trong. Đến khi kernel kill một process, nhiều request hợp lệ có thể đã thất bại.

## 9. Kiểu khuếch đại: bytes trên dây không phản ánh decoded bytes

Các bước có thể khuếch đại:

- Gzip/brotli decompression.
- Base64 decode rồi parse binary/JSON.
- Unicode normalization và string representation.
- XML entity expansion.
- JSON nesting thành object graph nhiều overhead.
- YAML aliases/references.
- GraphQL aliases/fragments thành resolver fan-out.
- Image dimensions thành raw pixel buffers.
- PDF/office document rendering.
- SQL result fan-out.
- Template loop expansion.

Một **compressed body cap** 1 MiB không bảo đảm decoded result dưới 1 MiB. Cần giới hạn trước, trong và sau các biến đổi theo khả năng API.

## 10. Input amplification ratio không phải hạn mức duy nhất

Định nghĩa đơn giản:

\[
A = \frac{\text{decoded size}}{\max(\text{compressed size}, 1)}
\]

Kiểm hai điều kiện:

\[
\text{decoded size} \leq B_{\text{decoded}}
\]

và khi áp dụng:

\[
A \leq A_{\max}
\]

Ratio giúp phát hiện một số trường hợp nén cực cao, nhưng **không đủ**: file nén 50 MiB với tỷ lệ bình thường vẫn có thể giải nén vượt memory budget; một payload nhỏ có ratio cao nhưng decoded size rất nhỏ có thể không đáng kể. Ngược lại image pixel expansion có thể lớn mà không phải compression ratio của HTTP body.

**Absolute decoded bytes + structural/resource budgets + concurrency caps** quan trọng hơn một tỷ lệ đơn lẻ.

## 11. Depth, breadth và số node của parser

Một object có thể sâu ít nhưng rất rộng:

```json
{
  "items": [
    {"id": 1},
    {"id": 2},
    {"id": 3}
  ]
}
```

Để khống chế memory cần ít nhất:

- Maximum nesting depth.
- Maximum total fields/elements/nodes.
- Maximum array length.
- Maximum string/field-name bytes.
- Maximum numeric token length.
- Maximum total decoded bytes.
- Maximum per-request parsing time.
- Safe behavior on duplicate keys/unsupported tokens.

Giới hạn chỉ depth không ngăn object phẳng có hàng triệu fields; giới hạn chỉ field count không ngăn một string cực dài.

## 12. Object overhead: 100.000 items không chỉ là bytes nguồn

Khi parser dựng objects:

- Mỗi object có header/metadata/allocator overhead.
- Hash map có capacity/slots và hashing.
- Strings có backing storage hoặc biểu diễn Unicode.
- Arrays/list có capacity có thể lớn hơn length.
- References/pointers dùng bộ nhớ.
- Key duplication/interning tùy runtime.
- Garbage collection có thêm metadata, generations hoặc fragmentation.

Vì vậy, một JSON 10 MiB có thể tiêu thụ **nhiều hơn** 10 MiB heap. Không mặc định một hệ số phóng đại chung cho Java/Python/Node/Go; cần **benchmark parser và object shape thực**.

## 13. Unicode: số ký tự không phải số bytes hoặc memory

Các khái niệm:

- UTF-8 bytes.
- Unicode scalar values/code points.
- Grapheme clusters.
- JavaScript UTF-16 code units.
- Bytes/bộ nhớ của runtime string representation.

`len(text)`, `text.length` hoặc thư viện đếm ký tự có thể khác số bytes wire/decoded. Một ký tự nhìn thấy có thể gồm nhiều code points.

Budget cần nói rõ đơn vị: **bytes**, **code points**, **UTF-16 units**, **array length**, **nodes**. Khi kiểm mạng và memory, ưu tiên byte limits ở đúng layer; UI character limits chỉ giúp UX/domain contract.

## 14. Streaming không tự bảo đảm bộ nhớ hằng

Streaming an toàn khi:

1. Không đọc toàn bộ body trước pipeline.
2. Có cap bytes tổng và decoded bytes.
3. Parser xử lý incremental/streaming hợp lệ.
4. Consumer xử lý mỗi chunk/record rồi giải phóng ownership.
5. Backpressure từ consumer làm producer giảm tốc.
6. Có limit cho unprocessed queue/buffer.
7. Cancellation/timeout đóng upstream/downstream đúng cách.
8. Không thu gom toàn bộ kết quả vào list để “render cuối”.
9. Không log nguyên payload.
10. Có tests quan sát peak memory.

Một generator trả từng chunk nhưng cuối cùng gọi `list(generator)` hoặc `readAllBytes()` vẫn có thể materialize toàn bộ.

## 15. Node.js: kiểm giới hạn trước khi gom Buffer

Ví dụ **sketch cho raw HTTP body trong Node.js**:

```javascript
async function readBounded(req, maxBytes) {
  if (!Number.isSafeInteger(maxBytes) || maxBytes <= 0) {
    throw new TypeError("Invalid maxBytes");
  }

  const chunks = [];
  let total = 0;

  for await (const chunk of req) {
    total += chunk.length;
    if (total > maxBytes) {
      throw new Error("BODY_TOO_LARGE");
    }
    chunks.push(chunk);
  }

  return Buffer.concat(chunks, total);
}
```

Đặc điểm:

- Kiểm **trước khi lưu chunk** vào array, tránh giữ toàn bộ quá giới hạn.
- Chunk hiện tại vẫn đã tồn tại; socket/middleware có thể đã buffer dữ liệu trước đó.
- Đo peak Buffer + array + concatenated Buffer: hàm vẫn có bản sao trong `Buffer.concat`.
- Production cần xử lý parser, HTTP status 413, stream abort/cleanup, slow clients và compressed body riêng.
- Nếu ứng dụng chỉ cần stream vào object storage, tránh `Buffer.concat` hoàn toàn.

Đây không phải body parser đầy đủ; đừng dùng như thư viện production thay cho middleware đã được kiểm.

## 16. Python: đọc streaming có giới hạn và tránh join không cần

Ví dụ **sketch** trên một async stream do framework cung cấp:

```python
async def read_limited(stream, max_bytes: int) -> bytes:
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")

    chunks = []
    total = 0

    async for chunk in stream:
        total += len(chunk)
        if total > max_bytes:
            raise ValueError("payload too large")
        chunks.append(chunk)

    return b"".join(chunks)
```

Giới hạn:

- `chunks` và `b"".join` tạo peak memory hơn chỉ `total`.
- Stream phải thực sự streaming; nhiều framework/body parsers đã materialize trước khi handler chạy.
- Nếu cần xử lý record-by-record, parse incremental và không `join`.
- Mọi compressed content cần decoded cap riêng.
- Nếu exception, cần quản lý connection/stream/job cleanup theo framework.
- Dùng framework-provided 413 handler và request lifecycle guard trong production.

Một `len(request.body)` sau khi framework đọc toàn bộ body **quá muộn** để chặn allocation ban đầu.

## 17. Java/JVM: heap cap không phải toàn bộ process memory

Trong JVM có:

- Java heap.
- Metaspace, code cache, thread stacks.
- Direct ByteBuffers và off-heap/native allocations.
- JNI/native decoders.
- GC/runtime memory.
- Mapped files, TLS/buffers.
- Container/cgroup accounting.

Một config `-Xmx` bằng toàn bộ container memory limit có thể dẫn đến OOM ở native/cgroup trước khi Java heap chạm giới hạn.

Nguyên tắc:

1. Chừa headroom ngoài heap.
2. Kiểm parsing constraints của Jackson/XML/protobuf libraries theo version.
3. Dùng streaming APIs khi dữ liệu lớn.
4. Giới hạn request body ở proxy/servlet/app layers.
5. Đặt query fetch sizes/pagination và không collect all.
6. Theo dõi both heap used/committed và process/container memory.
7. Load test với GC logs và high concurrency.
8. Không coi `OutOfMemoryError` là validation exception có thể recovery chắc chắn.

## 18. Go: stream từ http.Request với hard byte cap

Ví dụ net/http:

```go
func handle(w http.ResponseWriter, r *http.Request) {
    const maxBytes = 64 << 10 // Example 64 KiB budget.
    r.Body = http.MaxBytesReader(w, r.Body, maxBytes)
    defer r.Body.Close()

    var input struct {
        Status string `json:"status"`
    }

    decoder := json.NewDecoder(r.Body)
    decoder.DisallowUnknownFields()

    if err := decoder.Decode(&input); err != nil {
        http.Error(w, "invalid or oversized body", http.StatusBadRequest)
        return
    }
    // Also reject trailing JSON values in production.
    // Apply domain limits and authorization before side effects.
}
```

Đây là **đoạn minh họa**, không gồm imports/method details để thành handler production:

- `MaxBytesReader` giới hạn bytes đọc từ request body tại boundary này; nếu middleware đã decode/decompress trước đó, giới hạn cần đặt **trước** phép tăng kích thước.
- Khi nhận lỗi quá giới hạn nên map sang HTTP 413 với handling phù hợp, thay vì 400 chung như sketch.
- `DisallowUnknownFields` không tự giới hạn nesting, string length, số items hoặc các duplicate JSON keys.
- `Decode` một lần không tự reject multiple top-level JSON values; kiểm EOF/trailing data.
- JSON Decoder vẫn có thể allocate objects/strings; benchmark peak và thêm domain caps.

## 19. .NET: giới hạn transport/body và downstream allocations

Với ASP.NET Core/managed code:

- Kestrel request-body limits và reverse-proxy limits có thể đặt ở các lớp khác nhau.
- Multipart/form limits không thay raw body cap trong mọi route.
- `System.Text.Json` có depth/config options; còn cần field/array/domain caps.
- `IAsyncEnumerable`/streaming APIs giúp tránh materialize toàn bộ results nếu consumer cũng streaming.
- `ArrayPool`/`MemoryPool` dùng để giảm allocations nhưng phải giữ ownership/lifetime đúng.
- Image/PDF/native libraries có off-heap memory.
- LOH/GC và process RSS/container memory cần theo dõi.
- Cancellation token phải được truyền tới DB/network/workers khi phù hợp.
- Response writes và buffers cũng tiêu thụ memory dưới high concurrency.

**Đừng suy serializer typed DTO tự bảo đảm budget**; một string/array hợp lệ theo type vẫn có thể rất lớn.

## 20. Container/cgroup memory limit là hàng rào cuối

Kubernetes/Docker memory limits có thể tạo cgroup memory cap; khi vượt, process có thể bị OOM-kill tùy kernel/runtime/config. Hệ quả:

- Mất in-flight requests/jobs.
- Restart loop và giảm availability.
- Bị retry lại các actions không idempotent.
- Queue backlog dồn vào replicas còn lại.
- Autoscaling phản ứng chậm hoặc làm tăng tải downstream.
- Cache warm-up khiến memory tăng ngay sau restart.
- Alert flood che nguồn gây quá tải.

Do đó, cgroup limit cần đi cùng **early rejection, per-operation budgets, concurrency caps, bounded queues và cancellation**. Không dùng OOM-kill như cơ chế validate dữ liệu bình thường.

## 21. HTTP ingress: Content-Length không phải nguồn tin duy nhất

Cần xem:

- `Content-Length` có tồn tại, hợp lệ và được proxy/backend diễn giải thống nhất không?
- Transfer-Encoding/chunked và streaming bodies có hard byte cap không?
- HTTP/2/HTTP/3 stream flow-control có bị nhầm với application allocation limit không?
- Proxy có buffer request trước khi app nhận không?
- Client disconnect có làm app ngừng parse/queue work không?
- Header count, tổng header bytes, cookie và URL length có giới hạn riêng?
- Compressed body được giải nén tại proxy hay app?
- Route exceptions cho uploads/webhooks có vượt ngân sách không?

`Content-Length` có thể không hiện diện hoặc không phản ánh **decoded representation**. Không dùng header từ client thay việc đếm bytes thực tế.

## 22. Multipart uploads: file limit khác aggregate limit

Multipart có thể chứa nhiều parts, files nhỏ nhưng tổng rất lớn, fields văn bản dài, filenames/headers quá mức hoặc archives nén cần parse downstream.

Cần budgets:

1. Total decoded request bytes.
2. Maximum number of parts.
3. Per-part header bytes/count.
4. Per-file và tổng file bytes.
5. In-memory threshold trước khi spill sang disk.
6. Temporary disk usage/retention.
7. Max concurrent uploads per tenant/service.
8. Downstream archive/document parser budget.

**Spill sang disk làm giảm memory pressure nhưng không loại DoS**: temp disk, I/O và file descriptors vẫn cần giới hạn. Một middleware có “file size cap” không mặc nhiên giới hạn field count hoặc aggregate multipart.

## 23. JSON: đúng kiểu dữ liệu vẫn có thể quá lớn

JSON parser có thể nhận:

- Một string dài bất thường.
- Array nhiều phần tử.
- Keys trùng hoặc quá dài.
- Nhiều cấp nested object/array.
- Numeric token rất dài.
- Các nested fields có type hợp lệ nhưng fan-out lớn.

Ví dụ domain contract:

```json
{
  "status": "open",
  "ids": [1, 2, 3],
  "limit": 20
}
```

Không chỉ kiểm `ids` là array; phải giới hạn chiều dài, `status` theo enum, `limit` theo range, reject unknown fields nếu contract yêu cầu, cap tổng decoded bytes, depth và duplicate critical keys.

**JSON parsing không tự trở thành sanitizer cho NoSQL operator injection hoặc memory exhaustion**.

## 24. XML/XXE: ngăn expansion trước khi cấp phát lớn

XML entity expansion, DTD hoặc tree building có thể tạo amplification.

Thực hành:

- Disable/reject DTD/external entities theo use case.
- Không cho external file/network resolver nếu không cần.
- Giới hạn decoded bytes, elements, depth, attributes, text-node length.
- Dùng SAX/StAX/incremental parser khi thích hợp.
- Kiểm XInclude/XSLT imports và URI resolvers riêng.
- Kiểm mọi consumer: API, worker, ETL, legacy batch.
- Không fallback permissive parser khi parse error.
- Có memory/time quotas cho native XML lib.
- Test với dummy DOCTYPE/safe large structure trong sandbox.

**Tắt XXE không tự an toàn XPath expression; XPath variable binding không giới hạn XML entity expansion**.

## 25. YAML aliases và unsafe deserialization

YAML anchors/aliases, custom tags và constructors có thể tạo vấn đề memory hoặc thực thi.

Budget:

- Safe loader với accepted types cho untrusted input.
- Total bytes, nesting, aliases, node count.
- Không deep-copy shared alias graph vô hạn.
- Không tạo arbitrary classes/constructors.
- Phát hiện cycles khi traverse/serialize.
- Limit output khi convert YAML→JSON/HTML.
- Không log full document vào parser errors.
- Không fallback unsafe loader.

Alias thường có thể được biểu diễn bằng **tham chiếu**; impact thực phụ thuộc thư viện và thao tác expand/clone. Tránh tuyên bố mọi alias tự làm tăng memory cùng một hệ số.

## 26. CSV/TSV/NDJSON: streaming theo record

Mặc dù line-oriented thường thuận lợi cho streaming, phải kiểm:

- Max bytes per record/line.
- Max fields/columns.
- Max total records.
- Field length.
- Parser state cho quoted CSV field chứa newline.
- Số record đang buffer.
- Encoding/invalid UTF-8.
- Batch size và downstream writes.
- Partial-write/rollback/idempotency semantics.

`readlines()` hoặc `list(csv_reader)` có thể materialize toàn bộ data. Dùng bounded batches/backpressure.

**Spreadsheet formula injection** ở CSV là vấn đề output interpretation khác memory; cả hai cần kiểm riêng.

## 27. GraphQL: depth không đủ khi aliases fan-out

GraphQL có thể có depth thấp nhưng nhiều aliases/fragments, nested connection limits lớn, resolver N+1 hoặc batched operations.

Controls:

| Budget | Điều giới hạn |
|---|---|
| Query bytes/depth | Parser recursion |
| AST nodes/operations | Parse/validation memory |
| Estimated complexity | Field/alias fan-out |
| Per-connection page size | Result cardinality |
| Resolver concurrency | DB/in-flight memory |
| Response bytes | Serialization output |
| Deadlines/cancellation | Công việc tồn tại lâu |
| Subscription state | Long-lived allocations |

Complexity estimator nên được hiệu chỉnh theo chi phí resolver thật, không chỉ số field. Một scalar field kích hoạt DB aggregation có thể đắt hơn một nested object đã cache.

## 28. Protobuf/gRPC: typed messages vẫn có thể quá lớn

Các sources gây áp lực:

- `bytes` và `string` fields.
- Repeated/map fields.
- Nested messages và unknown fields.
- Message compression.
- Long-lived streams.
- Metadata/header size.
- Bounded hay unbounded producer buffers.

Đặt max received/decompressed message bytes, nested/array caps, in-flight stream messages, deadlines, concurrency và per-principal quotas.

**Valid Protobuf type không đồng nghĩa authorized hoặc bounded operation**. Một field có thể tạo query/CLI/source nếu app ghép nó vào interpreter.

## 29. Regex/ReDoS: CPU và memory là hai trục

Catastrophic backtracking chủ yếu làm tăng CPU/time, đồng thời khiến request contexts và buffers được giữ lâu, queue tăng, captures/retained matches tốn RAM.

Budget:

1. Input length trước regex.
2. Chọn pattern ít backtracking, hoặc non-backtracking engine khi phù hợp.
3. Timeout/cancellation thực thi thật.
4. Cô lập nếu untrusted regex patterns được hỗ trợ.
5. Bounded concurrency và queue.
6. Synthetic worst-case tests có giới hạn.
7. Theo dõi CPU, memory, latency cùng nhau.

**Chỉ tăng memory limit không chữa được exponential CPU behavior**. Sửa regex/engine và giới hạn công việc.

## 30. Template rendering: output expansion và interpreter state

Nguy cơ:

- User-controlled template source.
- Recursive includes/loops.
- Large collections trong render context.
- Filters tạo bản sao string.
- HTML encoding làm output dài hơn.
- Renderer materialize toàn bộ trước streaming.
- Custom functions gọi DB/file/network.

Controls:

- Trusted template source khi không cần user authoring.
- Constrained engine/sandbox có review nếu thật sự hỗ trợ templates do user viết.
- Max render output bytes.
- Maximum iterations/depth/time nếu engine hỗ trợ, hoặc restricted worker.
- Bounded DTO collection sizes.
- No unnecessary file/network functions.
- Runtime memory/CPU quotas.

Output encoding là biện pháp bảo vệ XSS theo context, **không tự là memory budget**.

## 31. SQL query result: LIMIT không bảo đảm ít memory

Một query `LIMIT 100` vẫn có thể join/sort/hash rất nhiều rows ở DB, trả từng row chứa blob lớn hoặc chạy nhiều lần đồng thời.

Cần:

- Parameterized scalar values; allowlisted dynamic identifiers.
- Max page size/row count.
- Projection tránh large blob columns.
- DB statement/transaction timeout.
- DB workload memory settings (theo provider).
- Streaming cursor/fetch size khi driver thực sự hỗ trợ.
- Query plan/indexing review.
- App concurrency controls.
- Tenant/resource authorization.

**Memory của DB server và API process là hai ngân sách khác nhau**. Không suy `LIMIT` giúp mọi query có bounded DB memory.

## 32. NoSQL: operator injection và memory exhaustion tách riêng

Hai rủi ro:

1. Untrusted object trở thành query operator tree.
2. Aggregation/query tạo result cực lớn.

Review:

- Strict DTO và server-owned operator/field mapping.
- Tenant scope từ verified principal.
- Pipeline stage/aggregation complexity.
- Bounded `$in` arrays, sort/skip/limit.
- Cursor batch sizes và lifecycle.
- Projection tránh blobs.
- Streaming thay `toArray()` khi result lớn.
- Provider-specific query time/memory controls.
- Client buffer và concurrency budgets.

Một `find(filter).toArray()` có thể gây OOM dù filter không bị inject.

## 33. ORM eager loading và object graph

ORM có thể giữ nhiều memory qua:

- Eager loading nested relations.
- Identity map/unit-of-work.
- `all()`/`ToList()`/`findAll` không giới hạn.
- N+1 queries.
- Recursive serialization.
- Lazy loading trong HTML/template.
- Long-lived sessions/transactions.
- Reference cycles và caches.

Cách xử lý:

- DTO/projection chỉ fields cần.
- Bounded pagination/child count/depth.
- Streaming query nếu provider hỗ trợ.
- Clear identity map theo batches.
- Quản lý lifetime sessions.
- Đặt DB timeouts, pool limits.
- Đo heap/RSS/GC và query count.

**ORM parameterization là SQLi defense cho values; không tự chống memory expansion của object graph**.

## 34. Caching: chống stampede và unlimited cardinality

Memory DoS có thể đến từ:

- Query strings tạo keys gần như vô hạn.
- Cache entries/value quá lớn.
- TTL dài hoặc không eviction.
- Per-tenant quotas thiếu.
- Canonicalization mismatch tạo duplicate entries.
- Cache stampede cho expensive misses.
- Negative caches không bounded.
- Cache key thiếu tenant/authz scope dẫn tới data leak.

Controls: memory cap, eviction, max entry size, key cardinality, tenant quotas, bounded TTL, request coalescing, memory metrics và resource-safe cache keys.

**Cache làm tăng hiệu suất chỉ khi lifetime và kích thước được ràng buộc**.

## 35. Queue/broker: prefetch và live working set

Broker không chứa payloads trong heap app vĩnh viễn, nhưng prefetch/in-flight messages trong workers có thể tiêu thụ nhiều memory.

Mô hình ước lượng:

\[
M_{\text{worker live}}\approx
N_{\text{prefetch}}\times M_{\text{decoded message}}
+
N_{\text{active}}\times M_{\text{job working set}}
\]

Thực tế cần tính client buffering, copies, retries và GC.

Một worker prefetch 16 messages (mỗi decoded message 2 MiB) và chạy 4 jobs (mỗi job 24 MiB peak) đã có memory đáng kể trước khi cộng baseline/runtime buffers.

Giới hạn prefetch, in-flight, active jobs và ack/retry behavior. Không đẩy hàng nghìn messages lớn vào client library chỉ vì broker cho phép.

## 36. Worker concurrency: ước lượng từ peak job memory

Ví dụ worker có 256 MiB **còn lại dành cho jobs**, mỗi heavy job peak 80 MiB:

\[
C_{\max} \leq \left\lfloor \frac{256}{80}\right\rfloor=3
\]

Đây chỉ là upper bound đơn giản. Phải chừa overhead/uncertainty; không mặc định chạy 3 nếu peak chưa được xác minh.

Thiết kế:

- Per-job-type concurrency.
- Per-tenant quotas.
- Prefetch khác active jobs.
- Retry/DLQ/idempotency.
- Cancellation/orphan cleanup.
- Heavy converters ở worker pool riêng.
- Cgroup per worker.
- Autoscaling có memory/queue signals.

Worker bị OOM rồi retry cùng job không giới hạn có thể gây **self-sustaining retry storm**.

## 37. Archive decompression: tránh memory/disk amplification

Một archive có thể có tổng decoded bytes lớn, nhiều entries, nested archives, special paths hoặc symlinks.

Budgets:

1. Total compressed bytes.
2. Total **actual extracted** bytes trong lúc decode.
3. Per-entry size và entry count.
4. Nested archive depth.
5. Time/cancellation.
6. Temp disk quota và file count.
7. Safe extraction paths, no traversal.
8. Restricted converter memory.
9. Output schema and scanning policy.
10. Không tin chỉ metadata claimed uncompressed size.

Dùng synthetic bounded archives trong tests; không chạy vật liệu phá hoại trên production.

## 38. Image, PDF và office converters: pixel/page budget

Image bytes trên network nhỏ có thể trở thành raw pixel buffers lớn.

Mô hình:

\[
M_{\text{pixels}}\approx W\times H\times C
\]

`W,H` là dimensions; `C` bytes/pixel phụ thuộc representation. Native libraries còn có intermediates/metadata/copies.

Controls:

- Pixel/dimension cap trước full decode nếu thư viện hỗ trợ.
- Frame/page count.
- DPI/render scale.
- Concurrent pages/frames.
- Time and memory quotas.
- No unneeded external resource fetch.
- Sandboxed converter non-root, constrained filesystem/egress.
- Native memory telemetry.

**Max uploaded MB không đủ** nếu decoder có thể mở bitmap rất lớn.

## 39. WebSocket và long-lived streaming sessions

Risks:

- Fragment reassembly trước size validation.
- Unbounded inbound/outbound buffers.
- Slow clients giữ messages.
- Subscriptions giữ state lâu.
- Fan-out tới nhiều clients.
- Không cleanup sau disconnect.
- Per-message authorization bị bỏ qua.
- Event queue không giới hạn.

Budgets: decoded message bytes, outgoing bytes/session, concurrent sessions/subscriptions, queued events, idle timeouts, slow-consumer drop policy và memory metrics.

Handshake thành công **không đồng nghĩa** message nào cũng được phép hoặc đủ nhỏ.

## 40. Response serialization: request nhỏ vẫn tạo response lớn

Một `GET /reports?id=123` có thể đọc hàng nghìn entities và tạo JSON lớn dù request body rỗng.

Cần:

- Per-resource authz.
- Projection/pagination.
- Max response bytes nếu cần.
- Streaming JSON/NDJSON với bound.
- Serializer cycle/depth behavior.
- Bounded error output.
- Proxy buffering behavior.
- Client-disconnect cancellation.
- Large header constraints.
- Per-tenant expensive-response quotas.

Request-body cap không bảo vệ **output-side memory**. Streaming chỉ hữu ích khi không materialize toàn bộ object graph trước khi ghi chunk.

## 41. LLM/RAG và prompt injection: token budget khác memory budget

LLM-based systems có nhiều nguồn tăng memory:

- Conversation history và retrieved document chunks.
- Tokenization buffers.
- Model KV cache và serving batch memory.
- Embedding vectors và search result metadata.
- Tool request/response JSON.
- Streamed chunks bị UI/gateway accumulate.
- Concurrent inference sessions, tool loops và retries.
- Context tăng khi model “tự sửa” prompt nhiều lần.

Cần phân biệt:

| Budget | Vai trò |
|---|---|
| Context/token limit | Số tokens model nhận/xuất theo model API |
| Request decoded bytes | Raw text/tool JSON trước tokenization |
| Per-tool output bytes | Chặn response không giới hạn từ tools |
| Max retrieval chunks | Giới hạn RAG materialization |
| Max tool iterations | Ngăn tool loop |
| Model-serving memory | GPU/CPU/KV cache/batching |
| Per-user concurrent runs | Tránh một principal làm đầy workers |
| Egress/authorization policy | Chặn model-proposed action ngoài quyền |

**Prompt injection là vấn đề instruction/authority boundary**, không biến mất chỉ vì có token cap. Ngược lại, một tool gateway có authz đúng vẫn cần memory và output caps.

## 42. Vector search và embedding results: memory tăng theo k và chiều

Một kết quả embedding hay vector thường có số chiều cố định theo model; nhưng lưu quá nhiều vectors hoặc metadata trong RAM có thể tốn đáng kể.

Một ước tính thô:

\[
M_{\text{raw vectors}}\approx N\times D\times B
\]

- `N`: số vectors materialized.
- `D`: dimensions mỗi vector.
- `B`: bytes mỗi phần tử numeric.

Thực tế có overhead index, metadata, pointers, allocator và copies.

Thiết kế:

- Query `topK` có max theo use case.
- Giới hạn result metadata/document bytes.
- Chỉ fetch full documents cho authorized IDs.
- Không giữ toàn bộ search corpus trong process mỗi request.
- Per-tenant retrieval quota và timeout.
- Chunking có output-size budget.
- Không để retrieved untrusted content biến thành tool authority.

## 43. Temp storage, page cache và mmap

Memory pressure có thể xuất hiện từ:

- `tmpfs`/`emptyDir` memory-backed volume.
- OS page cache sau I/O.
- Memory-mapped files.
- Native libraries giữ mapped buffers.
- File upload spooling.
- Processed-image temporary surfaces.
- Large logs/traces queues.

Một file ghi vào `tmpfs` có thể được **tính vào memory cgroup**, không đơn giản “đã chuyển từ RAM sang disk”. Semantics phụ thuộc filesystem/container/kernel.

Cần:

- Chọn storage medium phù hợp.
- Quota temp bytes/inodes.
- Lifetime/cleanup và file descriptor limit.
- Không mount host sensitive paths.
- Memory cgroup telemetry.
- Limits ở nơi data được tạo, không chỉ nơi lưu.

## 44. Authorization guard cũng cần giới hạn tài nguyên

Authorization policy có thể phải:

- Load ACLs/roles lớn.
- Duyệt resource graph.
- Gọi policy engine từ xa.
- Kiểm hàng nghìn object IDs.
- Fetch permissions theo batches.
- Deserialize policy input.
- Cache decisions.

Không để một caller gửi hàng triệu IDs rồi buộc authz layer giữ toàn bộ trong RAM. Giới hạn:

- IDs/objects per request.
- Policy input size.
- Graph traversal depth/edge count.
- Parallel policy requests.
- Cache entries và key cardinality.
- Timeout/cancellation.
- No Permit on errors/indeterminate for protected actions.

**Từ chối khi hết budget phải fail closed cho hành động có quyền**, không nhảy sang logic “allow all để giảm latency”.

## 45. Garbage collection không thay admission control

Các runtime có garbage collector có thể thu hồi objects không còn reachable, nhưng:

- Allocations vẫn có thể vượt giới hạn trước khi GC thu kịp.
- Object references trong queue/cache giữ chúng sống lâu.
- GC pauses tăng p95/p99 latency.
- Memory fragmentation và high-water marks khác live set.
- Native memory không luôn do managed GC quản lý.
- Khi OOM xảy ra, recovery của toàn process có thể không đáng tin.
- Low-memory mode có thể gây retry/latency amplification.

Tối ưu **lifetime của data** và **concurrency**, không chỉ chỉnh GC flags. Kiểm cả heap allocation rate và RSS/cgroup peaks.

## 46. Memory fragmentation, pooling và buffer ownership

Một ứng dụng dùng memory pools để giảm allocation có thể:

- Giữ buffers quá lớn sau khi workload giảm.
- Rò leased buffers khi exception/cancel.
- Dùng lại buffer khi vẫn có consumer tham chiếu.
- Giữ dữ liệu nhạy cảm trong pool ngoài lifecycle mong muốn.
- Tạo peak khi pool tăng capacity.
- Pin off-heap/native memory.

Review:

1. Ai sở hữu buffer sau mỗi stage?
2. Khi nào phải release/return buffer?
3. Có try/finally/defer cho mọi nhánh lỗi không?
4. Max pool capacity có bị giới hạn?
5. Có zeroing/redaction requirements đối với dữ liệu nhạy cảm?
6. Có metrics pool size, leased, free và leaks?
7. Có tránh double-release/use-after-free không?

Pooling là **kỹ thuật hiệu năng**, không được dùng làm lý do nhận dữ liệu vô giới hạn.

## 47. Thiết kế pipeline streaming có ngân sách

Một pipeline tốt:

```text
Ingress bytes
  → count wire bytes, reject excess
  → bounded decompress + decoded-byte count
  → incremental parser + depth/node/string cap
  → domain schema validation
  → per-principal authorization
  → bounded processing batches
  → streaming sink with backpressure
  → explicit cleanup/cancellation
```

Tại mỗi bước:

- Có số liệu bytes/nodes/records đã tiêu thụ.
- Không chuyển toàn bộ untrusted data thành in-memory graph nếu không cần.
- Không thực hiện side effects trước policy/validation cần thiết.
- Nếu bắt buộc partial processing, có transactional/idempotent semantics.
- Khi upstream đóng, downstream cũng phải được hủy đúng cách.

Một lớp dùng streaming nhưng **lớp tiếp theo gọi `readAll`** có thể phủ nhận toàn bộ lợi ích.

## 48. Backpressure: giới hạn producer theo tốc độ consumer

**Backpressure** xảy ra khi consumer xử lý chậm, và producer phải chậm lại hoặc tạm dừng thay vì đổ dữ liệu vào buffer vô hạn.

Ví dụ:

```text
Fast client upload
    → bounded ingress stream
    → slow validation/DB/object-storage sink
    → backpressure toward client
```

Hoặc:

```text
DB cursor
    → serializer
    → slow HTTP client
    → bounded output buffer and cursor pause/cancel
```

Các anti-pattern:

- Event handler cứ `chunks.push(chunk)` vô hạn.
- Fire-and-forget promises trên mọi row.
- Producer gửi vào unbounded channel/queue.
- Callback `write` trả false nhưng producer vẫn ghi.
- Consumer rời đi nhưng producer tiếp tục build output.

Backpressure phải **xuyên qua pipeline**, không chỉ tại một stream object.

## 49. Cancellation: dừng upstream work khi client rời đi

Một client disconnect không bảo đảm DB query, subprocess hay worker đã dừng.

Cần:

- Propagate request deadline/cancellation tới database driver, HTTP client, renderer và tool calls.
- Hủy streaming/parsing và giải phóng buffers.
- Chấm dứt hoặc quản lý child processes đúng cách.
- Không hủy tác vụ nghiệp vụ đã commit/đang trong transaction một cách tùy tiện.
- Với async jobs, dùng trạng thái/capability/idempotency riêng để quyết định cancel.
- Đảm bảo finally/defer cleanup trong error/timeout paths.
- Dùng bounded retry policy, không tự lập lại sau cancel.

**Cancellation semantics phải được test**, vì nhiều API nhận token/timeout nhưng side effects có thể tiếp diễn sau khi response timeout.

## 50. CPU, memory và throughput liên quan nhưng không thay nhau

Giới hạn tài nguyên gồm:

- Memory bytes và live object count.
- CPU time/pattern complexity.
- Wall-clock deadline.
- Connections/sockets/FDs.
- Disk/temp space.
- Network bandwidth.
- DB query time/memory.
- Concurrent operations.
- Queue depth.
- External tool call budgets.

Một input gây ReDoS có thể khiến requests xếp hàng, từ đó **memory tăng gián tiếp**. Ngược lại JSON parsing nhiều allocations có thể làm GC tốn CPU. Không lựa chọn một metric duy nhất để quyết định system an toàn.

## 51. Per-user/tenant quota và fairness

Nếu chỉ có global hard memory cap, một tenant có thể chiếm tài nguyên của tất cả tenants khác.

Cần xem:

- Max concurrent heavy operations/tenant.
- Upload/decoded bytes limit theo action.
- Job count và queue in-flight quota.
- Per-tenant expensive search/report limits.
- Rate limits kết hợp cost weights.
- Authenticated principal và anonymous partitions.
- Burst allowance theo policy.
- Tenant allocation fairness/priority.
- Điều kiện revoke hoặc tăng quota có approval.
- Audit/metrics không dùng raw user IDs làm high-cardinality labels.

Không tin một `tenantId` trong raw request body để áp quota. Lấy tenant từ verified principal.

## 52. Admission control trước allocation nặng

**Admission control** quyết định có bắt đầu một công việc tốn tài nguyên hay không, dựa trên budget còn lại.

Ví dụ logic:

```text
Estimate operation class:
  lightweight-read
  medium-search
  heavy-export
  document-convert

At admission:
  authenticate and authorize
  validate cheap bounds
  reserve memory/work slot
  if no slot:
    reject/defer with bounded retry guidance
  else:
    parse/process within deeper budget
  finally:
    release reservation
```

Không nhất thiết biết chính xác bytes tương lai; dùng **cost classes + peak memory đo từ fixtures** và hard caps trong khi thực thi.

Đặt admission **trước** khi load toàn bộ document/query result. Nếu reservation chỉ thực hiện sau parsing đắt, gate quá muộn.

## 53. Bounded semaphore: công cụ không phải phép màu

Một semaphore giới hạn số jobs đang chạy nhưng:

- Chờ semaphore trong unbounded queue cũng giữ request context và memory.
- Reservation bị leak khi exception có thể gây starvation.
- Một job quá lớn vẫn gây OOM dù concurrency=1.
- Nhiều replicas chia sẻ cùng downstream resource.
- Priority/fairness cần chính sách.
- Deadline cho pending jobs phải được enforce.
- Không hold DB connection khi đang chờ semaphore.
- Kiểm cancellation khỏi waiting queue.

Thiết kế kết hợp:

- Bounded pending queue.
- Bounded active operations.
- Per-operation byte/object caps.
- Workload priority classes.
- Timeouts và cleanup.
- Metrics saturation/rejections.

## 54. Load shedding và circuit breaker

Khi memory pressure tăng, một hệ thống có thể:

- Từ chối heavy requests mới.
- Giảm concurrency của converter/report workers.
- Dừng một số optional features.
- Giảm kết quả search/page size trong **contract đã công bố**, không thay nghĩa dữ liệu âm thầm.
- Tạm hoãn noncritical batch jobs.
- Mở circuit với downstream overload để tránh retry storm.
- Báo `429` hoặc `503` theo loại giới hạn và policy.
- Ghi reason code và `Retry-After` khi phù hợp.

**Load shedding không được làm rơi authorization hoặc parser validation**. Không chuyển sang raw query/unsafe serializer vì “đường nhanh hơn”.

## 55. Fail closed khi budget vượt giới hạn

Ví dụ những sai lầm:

```python
try:
    return validate_and_process(payload)
except MemoryError:
    return unsafe_fast_path(payload)  # Anti-pattern.
```

Sửa tư duy:

1. Detect oversize/overcomplex **trước khi hết memory**.
2. Reject hoặc queue/defer theo contract.
3. Không chạy protected side effects khi validation/policy incomplete.
4. Cleanup temp files/streams/DB transactions.
5. Return bounded, generic error (không echo raw payload).
6. Không log object graph/stack dump khổng lồ.
7. Không retry mãi khi input luôn vượt budget.
8. Audit bounded reason code.
9. Xác minh error path cũng nằm trong memory budget.

**Không nên thiết kế `MemoryError`/OOM như exception bình thường có thể catch rồi phục hồi**; hệ thống có thể đã ở trạng thái không ổn định.

## 56. Response codes và contract khi vượt giới hạn

Các response thường gặp tùy lớp:

| Điều kiện | Phản hồi phổ biến | Lưu ý |
|---|---|---|
| HTTP request body quá lớn | 413 Content Too Large | Áp ở gateway hoặc app; xử lý connection lifecycle |
| Domain arrays/fields không hợp lệ | 400 hoặc 422 | Theo API contract |
| Quá nhiều requests/jobs theo quota | 429 Too Many Requests | Rate/quota policy, có thể có Retry-After |
| Temporary resource saturation | 503 Service Unavailable | Load shedding, không coi là input validation |
| Upstream timeout | 504 Gateway Timeout | Side effects có thể vẫn đang chạy |
| Backend parser/resource failure | 5xx theo tình huống | Không echo raw internals |

HTTP status không thay **side-effect evidence**. Ví dụ một 413 sau khi đã enqueue job là bug về thứ tự xử lý: admission phải xảy ra trước protected action.

## 57. Telemetry: nên đo cả dấu hiệu sớm và hậu quả

Các metrics gợi ý:

- Container/cgroup current/peak memory.
- RSS và process heap used/committed.
- Native/off-heap buffers nếu runtime hỗ trợ.
- GC duration/allocation rate.
- OOM kill/restart count.
- Bytes received/decoded per route class.
- Parser rejects theo `reasonCode`.
- Queue in-flight/prefetch/oldest age.
- Concurrent heavy operations.
- DB result bytes/rows và timeouts.
- Response size distribution.
- Tool output bytes và token/context budgets.
- Cache memory utilization/evictions.
- Temp disk/inode usage.
- Abort/cancellation/cleanup outcomes.

Dùng bounded labels như `routeId`, `workloadClass` và `reasonCode`. Không dùng raw payload, API token, URL hoặc user ID làm labels.

## 58. Phân biệt heap OOM, cgroup OOM và node pressure

Tình huống có thể khác:

- JVM heap `OutOfMemoryError`.
- Process RSS tăng do native/image decoder.
- Cgroup memory.max/limit bị vượt và process bị kill.
- Node pressure/eviction trên Kubernetes.
- Swap behavior tùy cluster/OS.
- Process killed do external watchdog.
- Python worker bị restart vì memory leak.
- Queue backlog khiến replicas đồng loạt tăng resident.

Triage cần biết **ai áp limit, process nào bị kill và memory category nào tăng**. Heap metrics “ổn” không loại trừ native/cgroup memory exhaustion.

## 59. Alerts: threshold phải dựa vào headroom và tốc độ tăng

Một alert tốt có thể kết hợp:

- Memory utilization trên ngưỡng theo workload.
- Tốc độ tăng memory/allocations.
- GC pressure/pause.
- Concurrent operations gần admission limit.
- OOM/restarts.
- Queue lag/prefetch.
- Spike của decoded-size rejects.
- Native buffer growth.
- Large response sizes.
- Correlation với deployment/config/parser changes.

Không chỉ alert khi memory đã chạm 99% hard limit; lúc đó **có thể quá muộn**. Nhưng threshold quá thấp làm noise; cần baseline từ tải thực và kiểm false positives.

## 60. Kiểm thử capacity, boundary và memory amplification

Một suite nên có:

1. Valid small input vẫn hoạt động.
2. Payload gần dưới/sát/trên mỗi limit.
3. Very large but syntactically valid JSON string.
4. Deep vs broad JSON/XML objects.
5. Compression: modest/large decoded output trong bounded fixture.
6. Many multipart parts và long headers.
7. Large DB result / giant individual field.
8. GraphQL aliases/resolver cost.
9. Template expansion với bounded loops.
10. Image dimensions/page count.
11. Long-lived WebSocket slow-consumer.
12. Burst of concurrent heavy jobs.
13. Client disconnect giữa processing.
14. Retry after timeout.
15. Policy/validator failure path.
16. GC/native memory under repeated requests.

Đo **peak process/container memory, latency, rejects và side effects**. Tests cần synthetic data và isolated environment; không dùng payload gây thiệt hại trên production.

## 61. Property-based tests cho memory invariants

Thay vì chỉ kiểm vài payload cụ thể, mô tả properties:

- Nếu decoded bytes > limit, parser reject **trước khi tạo protected side effect**.
- Nếu field/array length vượt schema, không query DB.
- Nếu nesting depth vượt budget, parser dừng với bounded error.
- Nếu job bị cancel, active allocation/reservation được release.
- Một reject không giữ raw body trong log/tracing.
- Số in-flight heavy jobs không vượt configured slots.
- Khi consumer chậm, buffered output không tăng vô hạn.
- Mọi non-Permit authorization outcome không thực thi protected action.
- Same semantic input dưới các representations được contract cho phép không bypass size limits.
- Một valid input nhỏ vẫn được chấp nhận sau khi xảy ra reject.

Property-based tools như Hypothesis/fast-check có thể sinh **bounded** structures; cần control seed, time và max examples. Không để test generator tạo vô hạn RAM rồi coi đó là kiểm thử service.

## 62. Fuzzing parser/resource boundaries có kiểm soát

Các mutation hữu ích trong isolated harness:

- JSON arrays nông nhưng rộng.
- JSON nesting sâu ở mức tăng dần.
- Duplicate keys/canonicalization variants.
- Long Unicode strings, invalid encoding.
- Compressed payload với decoded sizes đã biết.
- XML attributes/elements/DTD reject cases.
- YAML aliases/cycles khi library hỗ trợ.
- Multipart nhiều parts và truncated boundary.
- GraphQL alias/fragment combinations.
- CSV quoted field dài, nhiều line breaks.
- Protobuf repeated message fields.
- Image dimensions/page count metadata.
- Streaming client disconnect giữa chunk.
- Template loop output growth.
- Downstream unavailable/slow consumer.

Oracle gồm **reject category, peak memory, CPU/time budget, no unexpected side effect và cleanup**. Không viết fuzz corpus như tập payload để gây hại bên ngoài phạm vi; dùng synthetic bounded data.

## 63. Integration test: oversized request không chạm repository

Ví dụ ý tưởng FastAPI/Starlette test với fixtures thật của dự án:

```python
from unittest.mock import AsyncMock
import pytest

@pytest.mark.asyncio
async def test_oversized_input_rejected_before_db(
    api_client, repo_stub
):
    repo_stub.search = AsyncMock()

    response = await api_client.post(
        "/api/orders/search",
        json={
            "ids": list(range(1_000)),
            "status": "open"
        },
    )

    assert response.status_code in (400, 413, 422)
    repo_stub.search.assert_not_awaited()
```

**Không có một chuẩn tự động cho số 1.000**: fixture chỉ đúng nếu schema thật quy định array ngắn hơn, và repo stub được inject đúng vào handler. Integration test còn cần:

- Authn fixture hợp lệ để kiểm *size limit*, không chỉ bị chặn vì thiếu token.
- Bảo đảm request không enqueue worker/file/network call.
- Response bounded và không echo raw input.
- Test accepted input ngay dưới limit.
- Test compressed/decompressed boundary ở tầng thực xử lý.
- Test timeout/cancellation và cleanup.

## 64. Profiling: đo đỉnh thực tế, không chỉ đo file size

Một thử nghiệm baseline:

1. Chọn service version, runtime, CPU/memory settings.
2. Đặt instance trong environment cô lập có cgroup limit phù hợp.
3. Warm-up/cache theo traffic thật.
4. Đo idle/baseline memory.
5. Chạy các workload classes: small, typical, near-limit, oversized.
6. Tăng concurrency từng mức có kiểm soát.
7. Lấy peak heap, process RSS, cgroup accounted memory.
8. Kiểm native/mapped/temp allocations khi có.
9. Theo dõi GC, latency, errors và worker queue.
10. So current vs patched/parser-upgraded versions.
11. Ghi assumptions và measurement noise.
12. Đặt headroom/concurrency limit với dữ liệu thực.

Đừng lấy **heap after GC** làm đại diện cho peak resident. Dùng tool profiler phù hợp runtime và tuân thủ policy vì heap dumps có thể chứa secrets/PII.

## 65. Rollout: giảm limit phải bảo vệ cả người dùng hợp lệ

Khi hạ max body hoặc memory budget:

- Có thể phá bulk import/report jobs hợp lệ.
- Có thể tăng 413/422/429 hoặc 503.
- Có thể thay đổi thứ tự streaming/validation.
- Có thể làm tăng retries và queue backlog.
- Có thể gây fallback vào legacy unsafe path.
- Có thể ảnh hưởng partner webhooks chưa cập nhật contract.
- Có thể khiến sessions bị ngắt trong rolling deployment.

Quy trình:

1. Inventory current distributions của request/decoded sizes.
2. Định nghĩa accepted business maximum và exception workflow.
3. Có positive/negative tests, staged rollout.
4. Canary theo real representative traffic và synthetic probes.
5. Theo dõi reject reasons, memory peaks, p95/p99 latency, user impact.
6. Không giải quyết errors bằng `unlimited` hoặc bật parser permissive.
7. Cập nhật client docs, error guidance và support FAQs.
8. Rollback về **last-known-good safe config**, không khôi phục một điểm yếu đã biết.
9. Ghi approval, owner, expiry của các exceptions.

## 66. Incident response khi OOM hoặc memory spike liên quan input

Runbook ngắn:

1. **Xác định phạm vi:** version, service, pods, tenants, affected routes/jobs.
2. **Xác minh loại sự kiện:** heap OOM, native pressure, cgroup kill, node eviction?
3. **Giữ evidence:** metrics, traces, deployment markers, bounded logs; không dump raw secrets.
4. **Kiểm input classes:** compressed/decompressed size, parser rejects, query result sizes.
5. **Kiểm behavior:** high concurrency, queue prefetch, retries, tool output, conversion workloads.
6. **Phân loại:** traffic hợp lệ tăng đột biến, regression, malicious input hay downstream slowness?
7. **Contain:** lower concurrency, disable heavy action, rate-limit theo policy, isolate worker; có owner/approval.
8. **Không fail open:** không tắt authz/validation hay dùng raw query fallback.
9. **Không retry storm:** pause/redrive có kiểm soát và idempotency checks.
10. **Đo side effects:** DB/queue/file/network operations có thể xảy ra trước timeout.
11. **Sửa gốc:** parsed-size cap, structural limit, streaming, bounded query/worker output.
12. **Verify:** regression/stress tests với peak memory và successful normal requests.
13. **Rollout:** canary/monitor và check effective limits trên mọi replicas.
14. **Postmortem:** vì sao early guard, alert và capacity model không phát hiện.

**Không cần khẳng định “DoS attack” chỉ vì OOM**; memory leak hoặc legitimate load cũng có thể gây cùng triệu chứng. Attribution cần evidence.

## 67. Case study 1: HTTP gzip body nhỏ, decoded JSON lớn

### Bối cảnh giả định

API chỉ giới hạn `Content-Length` của HTTP compressed body. Một JSON body sau decompress lớn hơn nhiều so với cap mà handler kỳ vọng. Parser dựng object graph khiến worker RSS tăng.

### Sai ở đâu?

```text
Wire body limit passes
  → decompression allocates decoded body
  → JSON parser builds nested objects
  → schema validator rejects too late
```

### Sửa và kiểm chứng

- Limit compressed bytes tại ingress.
- Count actual decoded bytes trong quá trình decompress.
- Parser max depth/nodes/string lengths.
- Domain max arrays/fields.
- Reject before DB/queue side effects.
- Test đúng các ranh giới dưới/bằng/trên limit với synthetic body.
- Quan sát peak process/cgroup memory, không chỉ HTTP code.

### Bài học

**Input wire bytes là ngân sách khác decoded bytes**. Validation sau khi toàn bộ object graph đã được tạo có thể đến quá muộn.

## 68. Case study 2: JSON hợp lệ nhưng object graph phình

### Bối cảnh giả định

Một API tìm kiếm cho phép `filters` array không giới hạn. Mỗi filter là object nhỏ hợp lệ; request có rất nhiều filters và validation sâu tạo nhiều bản sao.

### Hướng sửa

- Max count cho `filters`.
- Max depth và total nodes.
- Streaming/early schema checks nếu framework hỗ trợ.
- Đổi DTO validation tránh deep copies không cần.
- Build query DSL từ approved bounded fields.
- Đừng spread raw objects vào NoSQL query.
- Kiểm memory và CPU khi arrays sát limit.
- Invalid filter không tạo DB call.
- Không nâng limit lên cực lớn khi một khách hàng báo lỗi; đánh giá legitimate use case/batching.

### Bài học

**Schema type safety không đồng nghĩa bounded data shape**. Thêm count/size budgets và an toàn query structure.

## 69. Case study 3: XML parser của worker không chặn expansion

### Bối cảnh giả định

API đã reject DTD trong XML, nhưng lưu lại raw bytes để worker parse lần nữa bằng parser có cấu hình khác. Worker thiếu decoded/node budgets và memory tăng.

### Điều tra

- Xác định parser instances/versions ở API và worker.
- Kiểm DTD/external entity/XInclude capabilities.
- Xem raw XML được truyền qua queue hay typed representation.
- Xác minh worker có network/file egress quyền nào.
- Kiểm worker prefetch và concurrent jobs.
- Dùng dummy XML trong sandbox, không gọi external resources thật.

### Remediation

- Thống nhất hardened parser policy ở mọi consumer.
- Bounded decoded bytes, nodes, depth và processing time.
- Streaming parser hoặc incremental tree construction.
- Worker runtime least privilege và egress restrictions.
- Test no network/file access, no job side effect khi reject.
- Không fallback permissive parser sau error.

### Bài học

Một parser đã hardened ở ingress **không bảo vệ consumer khác** nếu dữ liệu chưa được giới hạn tại thời điểm consumer parse.

## 70. Case study 4: SQL query an toàn cú pháp nhưng kết quả quá lớn

### Bối cảnh giả định

```python
cursor.execute(
    "SELECT id, body FROM reports WHERE tenant_id=%s",
    (verified_tenant,)
)
rows = cursor.fetchall()
```

Đoạn code đã bind tenant value, nhưng một tenant có rất nhiều reports/bodies lớn. API gọi `fetchall` rồi JSON serialize, làm memory tăng đột biến.

### Hướng sửa

- Pagination hoặc stream cursor theo driver.
- Projection tránh `body` nếu list API không cần.
- Result byte/row caps.
- DB statement deadline và query plan review.
- Bounded output serialization/backpressure.
- Per-tenant expensive-operation quota.
- Test legitimate large tenant.
- DB role/RLS/per-resource authz vẫn duy trì.

### Bài học

**SQL injection safety và memory safety là hai invariants khác nhau**. Parameterization không ngăn oversized result materialization.

## 71. Case study 5: GraphQL depth nhỏ nhưng resolver fan-out

### Bối cảnh giả định

Một GraphQL API có max depth 6 và rate-limit requests, nhưng một operation shallow dùng nhiều aliases lặp expensive resolver. Các resolvers chạy đồng thời và giữ nhiều DB result objects.

### Hướng sửa

- Operation complexity và alias/field count.
- Per-connection pagination.
- Resolver concurrency budgets.
- DataLoader batching/cache có giới hạn.
- Query-level response bytes cap.
- Bounded error extensions, no raw payload echo.
- Per-principal cost quota.
- Tests với AST shapes shallow-wide và deep-narrow.

### Bài học

Một giới hạn **độ sâu** không tự giới hạn **độ rộng, số resolver calls hoặc tổng bộ nhớ**.

## 72. Case study 6: PDF preview làm native memory vọt cao

### Bối cảnh giả định

Một document converter nhận file có kích thước upload hợp lệ nhưng nhiều pages/render scale cao. Native image rasterizer cấp phát buffers lớn ngoài heap runtime, trong khi dashboard chỉ đo managed heap.

### Hướng sửa

1. Giới hạn page count, dimensions, DPI/render scale.
2. Chỉ render pages cần thiết theo batches.
3. Cô lập converter trong process/container riêng.
4. Đặt cgroup memory/CPU/time/quota và non-root privileges.
5. Hạn chế filesystem/egress.
6. Không giữ images/frames sau khi output committed.
7. Theo dõi RSS/cgroup/native allocations.
8. Test concurrency và cancellation.
9. Quarantine failed outputs, cleanup temp.

### Bài học

**Heap nhỏ không loại trừ OOM do native allocations**, và file size nhỏ không bảo đảm decoded bitmap nhỏ.

## 73. Case study 7: Prompt/tool response kéo memory của agent

### Bối cảnh giả định

Một trợ lý AI đọc webpage không tin cậy rồi yêu cầu tool tổng hợp tài liệu. Tool trả response nhiều megabytes. Gateway gom toàn bộ lịch sử và tool outputs vào mỗi turn; nhiều runs song song làm memory tăng.

### Hướng sửa

- Limit retrieved chunks/bytes và tool output bytes.
- Context/token budget ở model API.
- Stream/summarize/truncate theo policy, không ngầm cắt thông tin quan trọng của tool action.
- Separate untrusted content khỏi high-trust instructions.
- Tool executor kiểm principal/action/resource và output schema.
- Max tool iterations và concurrent runs.
- No secret data in tool outputs/logs.
- Cancellation cleanup và bounded history retention.
- Kiểm phát hiện prompt injection/tentative tool call không có unauthorized side effect.

### Bài học

**Token budget, process memory budget và authorization budget là ba loại kiểm soát khác nhau**. Một prompt ngắn có thể kích hoạt tool output rất lớn.

## 74. Case study 8: Queue prefetch lớn gây OOM và retry storm

### Bối cảnh giả định

Worker được cấu hình prefetch 200 messages, trong khi chỉ xử lý 4 jobs đồng thời. Mỗi message có nested JSON, và client library giữ nhiều payloads/decoded objects. Khi worker OOM, broker redeliver jobs, các replicas còn lại cũng tăng memory.

### Hướng sửa

- Giảm prefetch theo measured active capacity.
- Bounded message bytes và decoded objects.
- Limit active job slots và waiting queue.
- Ack/retry/DLQ theo idempotency contract.
- Isolate heavy job types.
- Per-tenant quota và fairness.
- Backpressure producer nếu queues đã bão hòa.
- Không mất job provenance khi retry.
- Theo dõi cgroup memory, prefetch, active jobs, redelivery rate.
- Test under bounded load với worker restart và cleanup.

### Bài học

**Queue ở ngoài process không đồng nghĩa không tiêu thụ RAM trong consumer**. Prefetch + decode + retries tạo amplification đa tầng.

## 75. Worksheet: tính budget cho một service cụ thể

Điền bảng:

| Hạng mục | Giá trị / cách xác minh |
|---|---|
| Service/workload | `report-export-worker` |
| Runtime/container limit | Giá trị từ running deployment |
| Baseline memory | Số đo sau warm-up |
| Native/GC reserve | Peak component chưa nằm baseline |
| Operational headroom | Reserve theo variance/SLO |
| Available memory for jobs | Limit − các reserves không trùng |
| Active heavy job peak | Profile trong sandbox |
| Concurrent heavy jobs | Bounded admission slots |
| Prefetch/queued payload bytes | Measured + protocol cap |
| Max decoded input per job | Applied at decoder |
| Max parser depth/nodes | Applied before large graph |
| Max DB result rows/bytes | Query and consumer cap |
| Max output artifact bytes | Streaming output contract |
| Timeout/cancellation | Actual downstream enforcement |
| OOM/reject telemetry | Metrics and reason codes |
| Tenant quota | Derived from verified principal |
| Owner/review date | Team, release and tests |

Bài tập minh họa: container 512 MiB, baseline 160 MiB, native reserve bổ sung 96 MiB và headroom 64 MiB ⇒ còn 192 MiB cho heavy requests. Nếu peak 30 MiB/request, phép chia cho ra tối đa 6 về mặt số học, **nhưng phải giảm nếu có overhead/concurrency uncertainty**. Không copy con số 6 sang production nếu chưa profile tải thực.

## 76. Bảng quyết định nhanh: đặt limit ở đâu?

| Triệu chứng | Lớp kiểm đầu tiên | Control trọng tâm |
|---|---|---|
| Body lớn từ client | Ingress/gateway/app | Wire bytes limit |
| Body nhỏ nhưng decompressed lớn | Decompressor | Decoded bytes/ratio/timeout |
| JSON array quá nhiều items | Parser/DTO | Count/depth/total nodes |
| XML entity expansion | XML parser | Disable DTD/external entities, node/byte caps |
| YAML alias graph | Loader/consumer | Safe loader, depth/node/cycle controls |
| GraphQL shallow alias fan-out | GraphQL validator/resolvers | Complexity/resolver quotas |
| SQL fetchall OOM | DB/query/serializer | Pagination/projection/streaming |
| NoSQL aggregation huge | Repository/driver/DB | Typed pipeline, cursor/result cap |
| PDF preview native OOM | Converter worker | Pixel/pages/DPI/RSS cap |
| WebSocket slow clients | Session output buffers | Backpressure/drop policy |
| Cache growing forever | Cache layer | Size/entry/cardinality/TTL bounds |
| Agent tool returns giant JSON | Tool gateway | Response bytes, chunks, tool iterations |
| Worker restarts repeatedly | Queue+runtime | Prefetch/concurrency/ack/retry limits |
| Regex slow + requests pile up | Validator/regex engine | Safer pattern, input/time/concurrency budget |
| Heap fine, cgroup OOM | Runtime/native/filesystem | RSS/cgroup/tmpfs/native telemetry |

Đặt limit **sớm nhất có thể**, nhưng không kỳ vọng một layer nhìn thấy mọi representation.

## 77. Những hiểu nhầm phổ biến

### “Content-Length nhỏ thì request không gây OOM”

Sai. Dữ liệu có thể mở rộng sau decompress/parse hoặc tạo work fan-out.

### “JSON schema type đúng thì memory an toàn”

Sai. String, array, object graph đúng type vẫn có thể quá lớn.

### “Chỉ cần max nesting depth”

Sai. Tài liệu nông nhưng rất rộng vẫn có thể tạo hàng triệu nodes.

### “Streaming luôn dùng bộ nhớ O(1)”

Sai. Middleware, client library hoặc consumer có thể buffer toàn bộ stream; cần backpressure và ownership đúng.

### “Kubernetes memory limit chính là request memory budget”

Sai. Cgroup cap là biện pháp cuối; OOM kill có thể ảnh hưởng nhiều requests và retries.

### “Tăng RAM sẽ sửa mọi input amplification”

Sai. Có thể chỉ dời ngưỡng sập; cần giới hạn tốc độ tăng, size và concurrency.

### “JVM heap còn dư thì không có memory pressure”

Sai. Native/off-heap, threads, page cache và cgroup memory có thể lớn.

### “SQL parameterized đồng nghĩa query tiết kiệm memory”

Sai. Query vẫn có thể trả result lớn hoặc sort/join đắt.

### “Bắt HTTP timeout là dừng toàn bộ backend”

Sai. DB, subprocess, worker và tool actions có thể tiếp tục.

### “NoSQL typed JSON thì không có operator injection”

Sai. Raw nested objects có thể đi vào query DSL; schema phải kiểm operators/fields.

### “LLM token cap là đủ bảo vệ tool gateway”

Sai. Tool outputs, retrieval và concurrency cần memory budgets; authorization cần policy riêng.

### “Chỉ cần rate limit theo IP”

Sai. Một request đơn lẻ vẫn có thể nặng; NAT/shared IP và tenant fairness cần kiểm.

### “Bị 413/429 nghĩa là không có side effect”

Không chắc. Nếu job đã được enqueue trước guard, side effect có thể xảy ra.

### “Không thấy heap tăng nghĩa là không có leak”

Sai. Native buffers, temp mappings và cgroup memory có thể tăng.

### “OOM là chắc chắn bị tấn công”

Sai. Legitimate load, regression, allocator leak hoặc cấu hình sai có thể gây cùng outcome.

## 78. Checklist triển khai memory budget cho injection/DoS

- [ ] Đã xác định untrusted input sources và parser/interpreter sinks.
- [ ] Có memory budget theo service, operation và tenant.
- [ ] Ghi rõ đơn vị bytes, MiB, nodes, items, frames, tokens.
- [ ] Memory cap/runtime baseline/headroom được đo trên running deployment.
- [ ] Native/off-heap/GC/threads/tmpfs được tính hoặc có reserve phù hợp.
- [ ] Maximum concurrent heavy operations được enforce.
- [ ] Pending queue và prefetch không vô hạn.
- [ ] Input wire bytes bị giới hạn trước buffer lớn.
- [ ] Compressed vs decoded bytes có limits riêng.
- [ ] Total decoded bytes/count trong lúc decompress/extract.
- [ ] JSON/YAML/XML có depth/node/string/alias caps.
- [ ] Duplicate security-critical keys được xử lý theo policy.
- [ ] Strict DTO cho arrays, fields, numeric range, unknown fields.
- [ ] GraphQL depth và complexity/aliases/resolvers đều có controls.
- [ ] gRPC/Protobuf message, stream và metadata limits phù hợp.
- [ ] Multipart part count/headers/file/aggregate bytes và temp quota.
- [ ] Regex input/time/engine complexity được kiểm riêng.
- [ ] Trusted template source hoặc constrained renderer; output-size cap.
- [ ] SQL dùng parameter binds, identifiers allowlisted.
- [ ] DB query result rows/bytes, statement timeout và permissions.
- [ ] NoSQL query DSL typed, aggregation/cursor/result bounded.
- [ ] ORM không mặc định materialize unbounded collections.
- [ ] Response serializer có paging/stream/output controls.
- [ ] Caches có max memory, entry size, key cardinality và eviction.
- [ ] Queue messages/prefetch/active jobs bị giới hạn.
- [ ] Large file/archive/image/PDF converters có riêng limits và sandbox.
- [ ] LLM retrieval/context/tool output/call counts có budgets độc lập.
- [ ] Policy/authorization failures không mở protected action.
- [ ] Backpressure hoạt động từ sink trở lên.
- [ ] Client disconnect/cancellation giải phóng in-flight work.
- [ ] Retry bounded/idempotent, không tạo storm sau OOM.
- [ ] Error responses/logs bounded, không echo raw payloads/secrets.
- [ ] Per-tenant quotas dùng verified principal.
- [ ] Valid requests gần dưới limit vẫn thành công.
- [ ] Oversized requests bị reject trước DB/queue/tool side effects.
- [ ] Tests có synthetic large/deep/broad/compressed/slow-consumer inputs.
- [ ] Tests đo peak RSS/cgroup, GC, latency và cleanup.
- [ ] Metrics có container memory, OOM kills, rejects, inflight và queue lag.
- [ ] Alert thresholds phù hợp headroom, có owner và runbook.
- [ ] Config changes có canary, contract review, rollback an toàn.
- [ ] Không tăng limit/disable validation chỉ để làm CI hoặc dashboard xanh.
- [ ] No-data/telemetry gaps được ghi rõ khi điều tra.
- [ ] Specialist content QA được thực hiện ở bước riêng của quy trình.

## 79. Bài tập thực hành: thiết kế budget cho API tìm kiếm và export

Hệ thống giả định:

```text
POST /search
  → JSON body parse
  → DTO filter validation
  → NoSQL/SQL repository
  → paginated results

POST /export
  → authorized job
  → bounded queue
  → report worker
  → PDF/image renderer
  → object storage
```

### Yêu cầu

- Một container worker có memory limit theo deployment.
- Input tìm kiếm có filters/IDs arrays.
- Export có thể tạo PDF nhiều trang.
- Worker dùng queue prefetch.
- API dùng LLM tool để tóm tắt một phần report theo yêu cầu.
- Mỗi tenant chỉ được xử lý resources của mình.

### Câu hỏi

1. Đo những loại memory nào để chọn cap?
2. Cần limits gì trước `JSON.parse` hoặc framework DTO creation?
3. Giới hạn mảng IDs/query result ở đâu và theo đơn vị nào?
4. Có thể để `fetchall`/`toArray` cho export lớn không?
5. PDF page/DPI/native allocation cần ai quản lý?
6. Prefetch và active worker concurrency tính ra sao?
7. Khi client hủy export, side effects nào phải reconcile?
8. Vì sao LLM token budget không thay tool output size cap?
9. Làm thế nào để tenant B không ảnh hưởng tài nguyên tenant A?
10. Test nào chứng minh 413/422/429 không enqueue jobs trái ý?
11. Cần metrics nào để thấy memory pressure trước OOM?
12. Nếu giảm budget làm hỏng partner imports hợp lệ, rollout thế nào?

### Đáp án định hướng

- Có **tổng budget**, reserves và per-job memory peak đo từ profile.
- Ingress body cap + decoded-size cap + parser structural caps + domain DTO caps.
- Repository giới hạn result rows/bytes và xác thực tenant/resource.
- Export streaming/batching, worker riêng với PDF pixel/pages/render scale caps.
- Prefetch/cancel/ack/retry policy và bounded concurrency.
- Tool gateway kiểm response bytes/tokens/iterations và per-action authz.
- Negative tests xác nhận oversized/denied input **không tạo protected side effects**.
- Canaries và metrics cho memory/OOM/rejects/latency/queue backlog; exception có owner.

Không có một con số MiB đúng cho mọi ứng dụng; **cách xác minh peak allocation và trách nhiệm guard** mới là kết quả quan trọng của bài tập.

## 80. Tổng kết

**Memory budget** là cơ chế giới hạn tài nguyên để bảo đảm dữ liệu ít tin cậy không thể khiến parser, query engine, renderer, tool hoặc worker sử dụng bộ nhớ vượt năng lực của hệ thống. Nó bổ sung cho việc phòng ngừa injection ở ranh giới dữ liệu–cú pháp, không thay thế parameterization, output encoding hoặc authorization.

Sáu nguyên tắc:

1. **Đo đúng representation.** Wire bytes, decoded bytes, node count, object graph, heap, off-heap và cgroup memory không phải một giá trị.
2. **Giới hạn sớm và nhiều tầng.** Body/decoder/parser/DTO/query/output/tool cần guards riêng; hard OOM cap chỉ là vòng cuối.
3. **Tính concurrency trong budget.** Một request an toàn khi chạy riêng có thể gây OOM khi chạy song song với hàng chục jobs.
4. **Streaming phải có backpressure và cancellation.** Không materialize toàn bộ dữ liệu ở middleware/consumer; quản lý buffer lifetime và side effects.
5. **Fail closed khi không thể xử lý an toàn.** Reject hoặc defer có kiểm soát, không bỏ validation/authz hay dùng unsafe fallback; tránh retry storm.
6. **Kiểm bằng memory peaks và kết quả thật.** Positive/negative tests, synthetic amplification, metrics, canary, incident runbook và review theo từng workload.

Workflow đề xuất:

```text
Threat model and dataflow inventory
  → measure baseline and peak allocations
  → assign per-layer bytes/structure/output limits
  → reserve concurrency slots and headroom
  → enforce streaming/backpressure/cancellation
  → test normal, near-limit, over-limit and outage paths
  → verify no unexpected DB/queue/file/tool effects
  → deploy with telemetry, canary and safe rollback
  → revise budgets as traffic, parser and runtime change
```

Mục tiêu không phải đặt một con số `maxMemory` thật lớn để service “chạy được”, mà là **chứng minh mỗi nguồn dữ liệu và mỗi thao tác chỉ được tiêu thụ một lượng tài nguyên có chủ đích, có giới hạn, có thể quan sát và không làm sụp các chức năng hợp lệ khi gặp dữ liệu bất thường hoặc lưu lượng tăng đột biến**.

