# JSON parser limits: Giới hạn xử lý JSON an toàn trong framework

## 1. JSON parser limits là gì?

**JSON parser limits** là tập hợp những ràng buộc về **dung lượng, độ sâu, số phần tử, độ dài token, thời gian và tài nguyên** được áp dụng khi hệ thống tiếp nhận và diễn giải JSON. Mục đích là bảo đảm dữ liệu từ nguồn ít tin cậy không thể buộc ứng dụng tiêu tốn tài nguyên vô hạn, vượt hợp đồng dữ liệu hoặc len vào những interpreter phía sau dưới dạng cấu trúc điều khiển.

Trong chương **Framework operations** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, việc đặt JSON parser limits là một biện pháp **phòng vệ theo lớp** cho những API nhận JSON, song hành với **typed schema validation, parameterization, output encoding và authorization**. Module nghiên cứu injection khi dữ liệu chưa tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. JSON có thể chỉ là **vật mang dữ liệu**; nó trở thành nguy hiểm khi object, key hoặc string tiếp tục bị dùng như query syntax, template source, lệnh hoặc chỉ thị.

Một lỗi thường gặp là chỉ đặt `Content-Length` limit hoặc chỉ cấu hình `maxDepth` rồi kết luận API an toàn. Một document JSON có thể:

- **Nhỏ nhưng rất sâu**, làm parser/validator/traversal lặp đệ quy.
- **Nông nhưng rất rộng**, tạo nhiều object/array entries và làm cạn RAM.
- Chứa **một string hoặc number token rất dài**, khiến parser tạo allocation tốn kém.
- Nằm trong HTTP body **đã nén**, có wire size nhỏ nhưng size sau giải nén lớn.
- Hợp lệ theo JSON grammar nhưng **sai schema, sai quyền hoặc có dynamic query operators**.
- Được giải mã nhiều lần qua gateway, framework, service và database adapter với **các nghĩa khác nhau**.
- Kích hoạt **DB fan-out, batch side effects, logging hoặc serialization** lớn dù parse thành công.

> **Nguyên tắc:** Giới hạn phải được áp dụng **trước và trong khi** hệ thống tiêu thụ tài nguyên, và phải tiếp tục được enforce **sau parse theo schema/nghiệp vụ**. Không có một giá trị `maxJsonSize` duy nhất đủ bảo vệ mọi đường xử lý JSON.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xây dựng một **limit budget** cho raw bytes, decompressed bytes, depth, nodes, width, strings, keys, numbers và thời gian xử lý.
2. Phân biệt **HTTP ingress limits**, **JSON parser limits**, **schema limits** và **business/query budgets**.
3. Biết giới hạn nào **ngăn chi phí trước parse**, giới hạn nào chỉ kiểm được **sau khi parse**.
4. Cấu hình hoặc kiểm tra các framework phổ biến: **Express/Node.js, Python/Flask/FastAPI, Java/Jackson/Spring, .NET, Go và PHP**.
5. Phân biệt **JSON syntax**, media type, charset, duplicate keys, numeric precision và parser differential.
6. Chặn nested JSON được dùng làm **NoSQL operators, mass assignment hoặc resource-intensive query AST**.
7. Viết test oracle đo **status, side effects, resource usage và error disclosure** thay vì chỉ tìm HTTP 500.
8. Thiết kế metrics, alert, rollout, exception policy và regression tests cho parser limits.
9. Tìm các **đường parse ẩn** trong middleware, queues, log collectors và dependencies.
10. Giải thích tại sao limit là **defense in depth**, không thay parameterization, authentication/authorization và output encoding.

## 2. Ranh giới tin cậy và pipeline thực thi JSON

~~~mermaid
flowchart TD
    A["Client / webhook / partner JSON"] --> B["Ingress: request bytes, rate, media type"]
    B --> C{"Content-Encoding?"}
    C --> D["Bounded decompression or reject"]
    D --> E["JSON tokenizer/parser: syntax, token/depth limits"]
    E --> F["Schema / DTO: types, keys, arrays, ranges"]
    F --> G["Actor/resource authorization"]
    G --> H{"Downstream consumer"}
    H --> I["Typed SQL/NoSQL query builder"]
    H --> J["Business action / batch / worker"]
    H --> K["Template / HTML / API response"]
    I --> L["DB/resource budgets"]
    J --> L
    K --> M["Output/serialization budgets"]
    B -. "vượt giới hạn" .-> R["Safe reject; no side effects"]
    D -. "vượt giới hạn" .-> R
    E -. "vượt giới hạn" .-> R
    F -. "vượt giới hạn" .-> R
~~~

### 2.1. Vì sao phải chia nhiều tầng?

Một reverse proxy có thể giới hạn **độ dài HTTP body** nhưng không biết cấu trúc JSON. Parser có thể giới hạn nesting depth nhưng không biết **user có quyền sửa `role` không**. Schema có thể giới hạn `items` tối đa 100 nhưng không biết mỗi item khiến ứng dụng chạy **10 truy vấn DB hoặc 5 network calls**. Mỗi lớp cần một **ngân sách đo được**.

### 2.2. Các nguồn ít tin cậy

- HTTP JSON APIs và GraphQL-over-HTTP JSON envelope.
- JSON trong một trường form, multipart upload hoặc WebSocket message.
- Webhook và third-party API responses mà app gọi ra.
- Queue/kafka jobs chứa JSON do user/partner khởi tạo.
- JSON cất trong database, Redis, object storage rồi deserialize sau.
- JSON trong file import, ZIP package, test fixture hoặc serialized log.
- JSON được tạo bởi LLM/tool và truyền vào command handlers.

**Lấy từ service nội bộ hoặc database không làm dữ liệu tự trở nên tin cậy.** Một giá trị ít tin cậy có thể được **lưu và parse lại** ở worker có quyền cao hơn.

### 2.3. Tài nguyên bị ảnh hưởng

| Tài nguyên | Đường tiêu thụ | Nguy cơ |
| --- | --- | --- |
| Network | Wire upload/decompression | Bandwidth, memory, slow-body saturation. |
| CPU | Unicode decoding, tokenize, numeric parse | Long tokens, repeated work, request storms. |
| Heap | Tree build, DTO mapping, JSON copies | Large strings, many nodes, buffering. |
| Stack | Recursive parser/validator/serializer | Deeply nested arrays/objects. |
| DB | Nested filters, joins, batch operations | Query-cost amplification, unauthorized scope. |
| Worker pool | Validation, retry, queue processing | Concurrency exhaustion, retry storms. |
| Logs/APM | Dump raw body/error context | PII leakage, high cardinality, storage exhaustion. |
| Response | Serialization/HTML rendering | Large output, cache errors, secondary injection. |

## 3. Bảng phân loại giới hạn theo thời điểm

| Limit | Nơi áp dụng tốt nhất | Tránh hiểu nhầm |
| --- | --- | --- |
| **Wire body bytes** | Edge/load balancer/web server trước buffer. | Không tự bằng decompressed bytes. |
| **Decoded/decompressed body bytes** | Bounded streaming decoder trước JSON parse. | Không chỉ tin `Content-Length` do client khai. |
| **Character/UTF-8 policy** | Decoder/parser theo media type. | Bytes khác Unicode scalar/code-unit count. |
| **Nesting depth** | Streaming JSON parser/tokenizer nếu hỗ trợ. | Post-parse depth check không bảo vệ parser trước đó. |
| **Max string/number token** | Tokenizer/parser có built-in constraints. | Tổng body nhỏ không thay token constraints ở workload lớn. |
| **Object key/array width** | Streaming parser hoặc DTO/schema traversal. | Depth cap không giới hạn width. |
| **Total nodes/fields** | Parser token budget hoặc bounded traversal. | Một triệu node vẫn có thể nằm ở depth 2. |
| **Schema field/range/enum** | Typed schema validator. | JSON syntax hợp lệ không phải business-valid. |
| **Operation/query cost** | Query builder, service layer, DB. | Limit JSON size không chặn N+1 queries. |
| **Total work/time** | Worker deadline + cancellation + quotas. | HTTP timeout không luôn dừng worker. |
| **Response bytes** | Renderer/serializer/proxy. | Input nhỏ có thể sinh output lớn. |
| **Per-actor throughput** | Gateway/rate limiter/queue. | Per-request cap không chặn request flood. |

### 3.1. Một budget phải bao phủ cả quá trình

~~~text
wire bytes → decoded bytes → parser tokens → validated DTO
          → business actions → database/network work
          → response bytes → logging / APM
~~~

Nếu chỉ giới hạn đoạn giữa, hệ thống vẫn có thể bị **decompression bomb**, **query fan-out** hoặc **response amplification**. Các ngân sách không nhất thiết dùng cùng một ngưỡng hoặc đơn vị.

### 3.2. Bản đồ các failure modes

- `413 Payload Too Large`: body vượt request size theo contract.
- `400 Bad Request`: malformed JSON hoặc HTTP/media-type parse error phù hợp.
- `415 Unsupported Media Type`: Content-Type/Content-Encoding không được hỗ trợ theo API.
- `422 Unprocessable Content`: JSON đúng syntax nhưng sai kiểu/schema/business contract nếu API dùng mã này.
- `429 Too Many Requests`: vượt request rate/quota.
- `503 Service Unavailable` hoặc lỗi phù hợp: service quá tải thật; không nên biến mọi input không hợp lệ thành 503.

**HTTP status cụ thể là API contract**, không phải mã cứng phổ quát. Quan trọng là reject có kiểm soát, không lộ internal parser details và **không có side effects ngoài ý định**.

## 4. Raw bytes, decoded bytes và ký tự: không cùng một số

### 4.1. Content-Length không phải oracle tuyệt đối

HTTP `Content-Length` mô tả kích thước body trong một dạng truyền cụ thể. Header có thể thiếu, sai hoặc request có transport semantics khác; không sử dụng nó như bằng chứng duy nhất. Server cần **đếm bytes thực đọc** và xử lý request framing theo HTTP implementation an toàn.

### 4.2. Compressed request bodies

~~~text
Content-Encoding: gzip
compressed body:      2 KiB
decompressed JSON:  200 KiB
parser allocations: potentially more
~~~

Con số minh họa, không phải compression ratio của một payload cụ thể. Nếu edge chỉ giới hạn **compressed input bytes** còn framework tự giải nén sau đó, ngân sách sau giải nén có thể bị vượt. Cần **reject compressed requests nếu không cần**, hoặc limit **compressed bytes + decompressed bytes + decompression time/ratio** trong pipeline được kiểm soát.

### 4.3. Mỗi lần copy có thể tăng peak memory

~~~text
request buffer
 + inflated buffer
 + decoded string
 + parsed object graph
 + validated DTO copy
 + serialized log/error body
~~~

Một request 64 KiB **không đảm bảo** chỉ dùng 64 KiB heap; allocation/GC pressure có thể lớn hơn vì nhiều bản biểu diễn. Chọn ngưỡng dựa trên **profiling và concurrency**, không lấy wire size làm RAM estimate.

### 4.4. UTF-8 và Unicode code points

`"café"` có số UTF-8 bytes khác số characters tùy representation; JavaScript string `length` đếm UTF-16 code units, Python `len` đếm code points, Go `len(string)` đếm bytes. Nếu contract nói **tối đa 100 characters**, phải định nghĩa **byte, Unicode scalar, grapheme cluster hay code units**, và dùng đúng validator. Parser limit và business UI length limit có thể khác đơn vị.

### 4.5. Không tự động decode lặp nhiều lần

Một JSON string chứa `"\\u003c"` ở raw text có một quá trình **JSON escape decoding** theo parser; nếu code lại HTML decode hoặc URL decode bất chấp ngữ cảnh, data có thể chuyển nghĩa. Limit và validation phải gắn với **representation stage**. Không dùng loop “decode đến khi không đổi” rồi gọi đó là sanitizer.

## 5. Giới hạn độ sâu lồng nhau (nesting depth)

JSON cho phép object và array được lồng nhau. Một document có rất ít bytes vẫn có thể gây **đệ quy sâu** trong parser, mapper, validator, renderer hoặc generic tree traversal.

### 5.1. Định nghĩa độ sâu phải rõ

~~~json
{
  "a": {
    "b": [
      {
        "c": 1
      }
    ]
  }
}
~~~

Nếu root object tính là depth 1, hai object bên trong và array có thể làm depth lớn hơn các giới hạn nhỏ. **Libraries không nhất thiết đếm depth giống hệt nhau**; hãy kiểm semantics/version và test boundary `N-1, N, N+1`.

### 5.2. Kiểm trước và sau parser

- **Parser-level max depth**: có giá trị mạnh hơn vì chặn khi token nesting vượt ngưỡng.
- **Schema-level max depth**: cần khi contract có cấu trúc tự đệ quy hoặc field dạng JSON tùy ý.
- **Business operation depth**: ví dụ một filter tree có thể cho tối đa hai nhóm AND/OR dù parser nhận depth 32.

### 5.3. Ngưỡng không phải “càng cao càng tốt”

Một endpoint profile update có object cố định 3 tầng không cần nhận depth 1.000. Một endpoint import document tree có thể cần sâu hơn nhưng phải có **budget và worker isolation riêng**. Chọn ngưỡng từ **dữ liệu hợp lệ, peak workload, parser behavior và rủi ro**, rồi test compatibility.

### 5.4. Limit sau parse có điểm mù

~~~text
parse(raw)  -> parsed tree already allocated
checkDepth(tree) -> reject
~~~

Dù reject đúng schema, **chi phí parsing đã phát sinh**. Với bodies nhỏ có byte cap cứng, hậu kiểm có thể phù hợp như một lớp thêm; với input lớn, ưu tiên parser/tokenizer có **depth enforcement trước khi xây toàn bộ cây**.

## 6. Độ rộng, số nodes và độ dài arrays/objects

### 6.1. Depth 2 vẫn có thể rất lớn

~~~json
{
  "ids": [1, 2, 3, 4, 5]
}
~~~

Bản ví dụ nhỏ; thực tế một array có thể có rất nhiều phần tử nhưng depth không đổi. Nếu mỗi phần tử dẫn tới DB lookup, **`maxDepth` không chặn batch fan-out**.

### 6.2. Đếm theo nhiều chiều

- `maxArrayItems` trên từng array.
- `maxObjectMembers` trên từng object.
- `maxTotalNodes` trên cả tree.
- `maxTotalKeys` hoặc tổng byte của keys.
- `maxDistinctItems` nếu operation yêu cầu IDs duy nhất.
- `maxBatchOperations` và `maxRowsAffected` trong tầng nghiệp vụ.

### 6.3. Những sự khác nhau cần test

Một array 100 items có thể hợp lệ cho bulk import nhưng **không hợp lệ** cho `filter.roles` chỉ nhận tối đa 3 giá trị. Các limits cần **schema-path-specific** ngoài budget toàn cục.

### 6.4. Duplicates và array amplification

Một request có thể chứa lặp cùng ID hoặc object nhiều lần; uniqueness policy có thể giảm duplicate side effects nhưng **không thay raw size, count và per-actor rate controls**. Không nên gom/khử trùng lặp rồi bỏ qua việc client gửi 100.000 items ngoài contract.

## 7. String và property-name limits

### 7.1. Một string token dài là một kiểu tấn công tài nguyên

~~~json
{
  "message": "Một chuỗi rất dài"
}
~~~

Một trường `message` có thể dài vượt hàng MB dù tree chỉ có hai nodes. Parser sẽ cần đọc/giải mã escaped content; serializer/logging có thể copy string thêm lần nữa.

### 7.2. Phân biệt ba loại ngưỡng

1. **Tokenizer max string token length:** bảo vệ giai đoạn parse, tùy parser có hỗ trợ.
2. **Business field length:** `displayName` tối đa 80 chars, `comment` tối đa 2.000 chars.
3. **Total string bytes/chars:** ngăn quá nhiều strings riêng lẻ nhưng tổng content lớn.

### 7.3. Object property names cũng là input

Một tên key rất dài hoặc chứa Unicode phức tạp có thể tiêu tốn hashing/lookup memory và gây log cardinality nếu được dùng như label. Với DTO cố định, **reject unknown properties** và đặt limits lên tên key. Với dictionary dynamic, giới hạn **key count, key length, allowed grammar và value types**.

### 7.4. Unicode escape và decoded length

Raw `"\\u0061"` và decoded `"a"` có độ dài bytes khác nhau. Đừng suy rằng body nhỏ hoặc byte-count raw tương đương decoded char-count. Một số engines có giới hạn token length sau decode; test **đúng thứ mà phiên bản thư viện đó đo**.

### 7.5. Error response không nên echo nguyên trường dài

Khi validation fail, không trả `"invalid value: ..."` với full string hoặc serialize raw object vào stack/log. Dùng **field path code (đã kiểm), reason code, request ID và bounded metadata**; không tạo **response amplification và data leakage** trong error handler.

## 8. JSON numbers, precision và token length

### 8.1. JSON number grammar khác kiểu số của runtime

~~~json
{
  "quantity": 12,
  "price": 12.5,
  "estimate": 1e6
}
~~~

JSON grammar cho phép integer/fraction/exponent nhưng **ứng dụng** có thể chỉ chấp nhận positive integer nhỏ. Một parser dùng IEEE-754 `Number`, một parser dùng 64-bit integer, parser khác dùng arbitrary precision: cùng bytes có thể được xử lý khác nhau.

### 8.2. Number token quá dài

Một dãy hàng nghìn digits có thể khiến parser/arbitrary precision converter tốn CPU/RAM. Nếu parser hỗ trợ `maxNumberLength`, nên cấu hình. Ngoài ra **raw body limit, per-field numeric type/range, fixed decimal precision** rất quan trọng.

### 8.3. Numeric coercion và security

- `true` không được coi là số 1 khi field yêu cầu integer.
- `"100"` không tự thành integer nếu contract dùng strict type.
- `1.9` không nên bị truncate thành 1 để vượt check.
- Number ID lớn có thể mất precision trong JavaScript.
- `-0` có thể có representation khác qua runtimes.
- `1e100` có thể ngoài business range dù JSON syntax hợp lệ.

### 8.4. Nonstandard literals

`NaN`, `Infinity` và comments không thuộc **JSON grammar chuẩn**, dù một số parsers có chế độ mở rộng hoặc mặc định riêng. Định nghĩa strict mode rõ và test parser implementation thực tế; **không silently accept extensions** ở endpoint security-sensitive nếu contract không cho.

## 9. Duplicate keys, casing và parser differentials

### 9.1. Duplicate member names

~~~json
{
  "permissions": "viewer",
  "permissions": "admin"
}
~~~

Tài liệu có duplicate names là **một trường hợp cần policy rõ**. Parsers có thể first-wins, last-wins, reject hoặc giữ các pairs. Nếu gateway kiểm một nghĩa còn backend sử dụng nghĩa khác, authorization/validation có thể bị vô hiệu.

### 9.2. Reject duplicate keys tại ingress khi cần

Với những API thay role, quyền, thanh toán hoặc filter, policy **từ chối duplicate members trong từng object** dễ review hơn so với mơ hồ first/last-wins. Nếu parser đã tạo map, thông tin duplicate có thể **biến mất**; schema validator chạy sau đó không thể tự phát hiện raw duplicates.

### 9.3. Tên trường và case-insensitive binding

`"isAdmin"`, `"isadmin"` và `"ISADMIN"` có thể khác nhau hoặc được mapper coi tương đương, tùy framework/config. Một reverse proxy dùng exact-match allowlist nhưng DTO binder dùng case-insensitive names có thể tạo mismatch. Hãy kiểm **tên keys trong raw JSON và field binding thực tế**, không giả định mọi stack dùng cùng policy.

### 9.4. Unicode normalization

Hai property names có thể giống nhau về hiển thị nhưng khác Unicode code points. JSON parser không phải Unicode normalization service. Nếu hệ thống canonicalize names trước validation nhưng mapping lại diễn giải bằng cách khác, có thể sinh alias confusion. Với security-sensitive DTO, ưu tiên **fixed ASCII property names và reject unknown keys** thay vì hỗ trợ tùy tiện nhiều aliases.

### 9.5. Không phải mọi khác biệt đều là exploit

Một tầng chọn first value và tầng khác chọn last value chưa tự chứng minh privilege bypass. Cần chỉ ra **tầng validate A → tầng execute B**, request reachability và side effects. Ghi `PARSER_DIFFERENTIAL_CANDIDATE` nếu chưa có bằng chứng về impact.

## 10. Strict JSON grammar và Content-Type policy

### 10.1. Chỉ nhận media types được contract công nhận

Một endpoint JSON có thể dùng `application/json` hoặc media type dạng `application/*+json` nếu contract cho phép. Không tự parse body như JSON khi client gửi `text/plain`, multipart, XML hoặc một type không được hỗ trợ, trừ khi route được thiết kế rõ ràng như vậy.

### 10.2. Kiểm Content-Encoding riêng

`Content-Type` mô tả media type, còn `Content-Encoding` mô tả encoding như gzip/br. Một API không hỗ trợ compressed request bodies nên **từ chối encoding đó** hoặc yêu cầu edge giải nén theo quota được kiểm soát. Không để client chọn decode chain không giới hạn.

### 10.3. Charset và BOM

JSON trao đổi qua mạng thường dùng UTF-8. Tránh “thử mọi charset” khác nhau giữa proxy/backend; quy định charset/Unicode behavior và xử lý BOM theo parser/standard/API version. Invalid encoding phải **reject có kiểm soát**, không tự thay thế bytes mất mát rồi làm authentication/query khác nghĩa.

### 10.4. Top-level scalars

JSON grammar có thể cho top-level string, number, boolean hoặc null nhưng một API business thường chỉ nhận **object**. Parser chấp nhận syntax không có nghĩa DTO contract cho phép. Ví dụ `"hello"` là JSON hợp lệ nhưng sai endpoint yêu cầu `{"filter":...}`.

### 10.5. Trailing data và extension syntax

~~~text
{"a":1}{"b":2}
{"a":1} trailing-junk
~~~

Một API nhận **một JSON document** phải từ chối khi có giá trị thứ hai hoặc non-whitespace trailing bytes. Với NDJSON hoặc streaming multiple records, đó là **format khác** cần parser/budgets riêng, không nên lẫn với JSON endpoint.

## 11. Thiết kế limit budget theo API contract

### 11.1. Bắt đầu từ dữ liệu hợp lệ, không từ con số bất kỳ

Giả sử một API nhận profile settings:

~~~json
{
  "displayName": "Người dùng mẫu",
  "preferences": {
    "language": "vi",
    "alerts": ["email", "in_app"]
  }
}
~~~

Một profile settings endpoint không có lý do hợp lệ để nhận hàng chục MB, hàng nghìn phần tử hoặc nested structure tự đệ quy. Ngược lại, một endpoint import catalog có thể cần nhiều dữ liệu nhưng nên chạy trong **worker/batch flow tách biệt**, không dùng limits của route profile.

### 11.2. Ví dụ budget minh họa cho một route nhỏ

| Chiều | Ví dụ giới hạn cho test profile | Điều bảo vệ |
| --- | --- | --- |
| Body sau decode | 32 KiB | Không buffer input quá lớn. |
| Object/array depth | 8 | Không parse/validate cây quá sâu. |
| Total nodes | 256 | Ngăn tree nhiều elements. |
| Members/object | 32 | Giới hạn dynamic properties. |
| Items/array | 32 | Chặn batch fan-out ngoài hợp đồng. |
| Property name | 64 code units | Chặn keys dài; schema còn chặt hơn. |
| String field | Theo field, ví dụ 80 hoặc 2.000 chars | Hợp đồng và render bounds. |
| Number | Integer/range theo field | Không nhận enormous/exponent values. |
| Requests/actor | Theo hành vi hợp lệ và rate SLO | Chặn flood nhiều request nhỏ. |
| Work deadline | Theo service/DB SLO | Bounded latency/cleanup. |

Các giá trị là **minh họa để học thiết kế**, không phải tiêu chuẩn áp dụng cho mọi API. Khi triển khai cần **benchmark với payload hợp lệ, peak concurrency, memory overhead và các clients hiện có**.

### 11.3. Chính sách chung và chính sách theo route

Một framework có thể đặt `maxBodyBytes` global để bảo vệ ingress, nhưng những routes như file import, GraphQL batch hoặc telemetry ingestion có nhu cầu riêng. Cân nhắc **global hard ceiling** cộng **route-specific ceilings** rõ ràng, không vô tình mở cả ứng dụng chỉ vì một endpoint cần import lớn.

### 11.4. Explicit exceptions cần owner và expiry

Nếu một partner cần JSON 2 MiB thay vì 32 KiB, không tắt limits toàn cục. Tạo **route/profile riêng** với resource/cost quotas, xác thực, egress controls, monitoring, owner và test coverage. Không thêm ngoại lệ vô thời hạn từ header `X-Ignore-Limit` do client gửi.

## 12. Streaming parser và việc chặn trước khi cây được xây dựng

### 12.1. Tree parsing

~~~text
read entire body -> parse into object/tree -> validate -> execute
~~~

Dễ phát triển nhưng có **peak-memory cost** do buffer cộng object graph. Với body small và strict ingress limits, cách này có thể chấp nhận. Không thích hợp để tin rằng một post-parse depth walker tự ngăn parser-level CPU/stack exhaustion.

### 12.2. Streaming tokenization

~~~text
bounded reader
  -> JSON tokens (START_OBJECT, FIELD_NAME, VALUE, ...)
  -> per-token/depth/total-token counters
  -> typed field handler or bounded DTO
~~~

Nếu library hỗ trợ giới hạn **trong quá trình tokenizer** trước allocation lớn, đó là lớp mạnh hơn. Tuy nhiên handler của streaming parser có thể tự tạo một list không giới hạn hoặc chạy query trên từng token; cần **per-operation budgets**.

### 12.3. Một bộ đếm phải nhìn tất cả token

Một nested array có thể có depth 2 nhưng một triệu scalar items. Nếu parser chỉ dừng theo depth và string length, count/token limit hoặc **raw byte budget** vẫn cần thiết. Đối với JSON có whitespace rất nhiều, **raw bytes limit** là ranh giới trực tiếp tốt.

### 12.4. Deserialization streaming không tự “không bao giờ buffer”

Nhiều framework vẫn dùng parser streaming bên trong rồi **tạo toàn bộ DTO/tree**. Chỉ khi ứng dụng thật sự xử lý theo stream và có **bounded state**, memory mới được giới hạn theo workflow. Cần review actual implementation, không suy từ tên `JsonReader` hoặc `JsonParser`.

## 13. Node.js/Express: body size trước JSON parse

### 13.1. Ví dụ middleware có body limit và media type

~~~javascript
import express from "express";

const app = express();

// Trên route JSON này: từ chối compressed request bodies nếu không cần.
const jsonBody = express.json({
  limit: "32kb",
  strict: true,
  type: "application/json",
  inflate: false
});

app.post("/api/profile", jsonBody, (req, res) => {
  // Body đã được parse theo JSON grammar của middleware.
  // Tiếp tục validate DTO, depth/nodes, identity và quyền.
  return res.status(200).json({ accepted: true });
});
~~~

### 13.2. Điều ví dụ làm và không làm

- `limit` của body-parser/Express giới hạn **request body được middleware tiếp nhận** theo cách library xử lý. Không phải `maxDepth`, `maxArrayItems` hoặc query-cost limit.
- `strict:true` yêu cầu root JSON thuộc kiểu object/array theo hành vi của middleware, nhưng không chứng minh **root object đúng schema** hoặc loại bỏ unknown fields.
- `inflate:false` trong body parser được chọn để **không tự decompress compressed bodies** cho route; caller/proxy phải được cấu hình nhất quán. Nếu API cần gzip, áp **bounded decoding** trước parser và test cả wire/inflated budgets.
- Middleware không tự reject duplicate JSON keys theo security-sensitive policy; `JSON.parse`-style object mapping có thể làm mất duplicates.
- `type` chỉ mô tả media type được parse bởi middleware đó. Nếu request có Content-Type khác, `req.body` có thể không là parsed JSON. Handler phải **reject wrong content type**, không coi `undefined` là “object rỗng hợp lệ”.

### 13.3. Bản route có kiểm tra content type và post-parse validation

~~~javascript
app.post(
  "/api/preferences",
  jsonBody,
  (req, res) => {
    if (!req.is("application/json")) {
      return res.status(415).json({
        error: { code: "UNSUPPORTED_MEDIA_TYPE" }
      });
    }

    try {
      validateJsonBudget(req.body);
      const dto = validatePreferencesDto(req.body);
      // Identity/tenant lấy từ authentication middleware.
      // usePreferencesService(dto, req.authenticatedActor)
      return res.status(200).json({
        accepted: true,
        language: dto.language
      });
    } catch (err) {
      if (err instanceof InputContractError) {
        return res.status(422).json({
          error: { code: "INVALID_REQUEST" }
        });
      }
      // Unexpected errors đi vào generic error handler.
      throw err;
    }
  }
);
~~~

`validateJsonBudget`, `validatePreferencesDto` và `InputContractError` là helpers **được định nghĩa ở ứng dụng**, không phải built-ins của Express. Đoạn mã ở đây minh họa **thứ tự kiểm soát**, chưa cấu hình authentication, rate limiting hoặc error middleware đầy đủ.

### 13.4. Error handling cho parser errors

Nếu body parser ném lỗi trước route, cần generic error handler ánh xạ **size exceeded → 413, syntax error → 400, unsupported encoding/media type → 415 khi phù hợp**, trả **stable code**. Không trả raw `err.stack`, request body hoặc parser-internal paths cho client; không log body theo mặc định.

### 13.5. Điểm dễ bỏ sót trong Express

- `express.raw()`/`express.text()` ở route khác có limits khác.
- Middleware order: nếu một logger/body parser không bounded đã đọc body trước, `express.json(limit)` đặt sau không còn bảo vệ giai đoạn đầu.
- Proxy/decompression ở phía trước có thể làm bytes mà app nhìn thấy khác wire bytes.
- `req.body` có thể đến từ middleware khác, không phải JSON parser được review.
- Một endpoint GraphQL/webhook có parser riêng hoặc batched operations.
- Không đồng nghĩa `strict:true` là **strict schema/strict duplicate-key policy**.

## 14. Node.js: bounded traversal sau parse, có giới hạn rõ

Post-parse traversal giúp áp **tree business budgets** ngay cả khi framework parser không có options depth/nodes. Nó **không thay ingress byte cap hoặc parser-level constraints**, vì cây đã được tạo.

### 14.1. Thuật toán iterative để tránh tự đệ quy sâu

~~~javascript
class InputContractError extends Error {}

function validateJsonBudget(root) {
  const LIMIT = {
    depth: 8,
    nodes: 256,
    arrayItems: 32,
    objectMembers: 32,
    stringCodeUnits: 2000,
    keyCodeUnits: 64
  };

  const stack = [{ value: root, depth: 1 }];
  const forbiddenKeys = new Set([
    "__proto__", "prototype", "constructor"
  ]);

  let nodes = 0;

  while (stack.length > 0) {
    const item = stack.pop();
    nodes += 1;

    if (nodes > LIMIT.nodes || item.depth > LIMIT.depth) {
      throw new InputContractError("JSON tree budget exceeded");
    }

    const value = item.value;

    if (typeof value === "string" &&
        value.length > LIMIT.stringCodeUnits) {
      throw new InputContractError("String too long");
    }

    if (value === null || typeof value !== "object") {
      continue;
    }

    if (Array.isArray(value)) {
      if (value.length > LIMIT.arrayItems) {
        throw new InputContractError("Array too long");
      }
      for (const child of value) {
        stack.push({ value: child, depth: item.depth + 1 });
      }
      continue;
    }

    const keys = Object.keys(value);
    if (keys.length > LIMIT.objectMembers) {
      throw new InputContractError("Object too wide");
    }

    for (const key of keys) {
      if (key.length > LIMIT.keyCodeUnits ||
          forbiddenKeys.has(key)) {
        throw new InputContractError("Unsupported key");
      }
      stack.push({
        value: value[key],
        depth: item.depth + 1
      });
    }
  }
}
~~~

### 14.2. Tại sao dùng stack thay recursion?

Recursive validation tự nó có thể bị **call stack exhaustion** nếu parser cho phép tree sâu. Một explicit worklist cộng **depth/nodes budget** có điểm dừng rõ. Tuy nhiên một array rất rộng vẫn tạo worklist lớn trước khi một số nodes được duyệt; **kiểm array length trước khi push** như ví dụ là quan trọng.

### 14.3. Những giới hạn của hàm

- Nó đo `string.length` và `key.length` theo **UTF-16 code units**, không phải UTF-8 bytes hoặc grapheme clusters.
- `Object.keys` nhìn own enumerable properties; nếu downstream dùng object với inherited properties, chính downstream cũng cần **safe mapping**, không for-in tùy tiện.
- Hàm không phát hiện **duplicate raw JSON member names** vì parser đã làm mất thông tin.
- Chặn `__proto__`/`constructor` là **policy minh họa** phù hợp route settings; không tự là phương thuốc chữa mọi prototype pollution. Cách an toàn nhất khi cập nhật config là **map field names được server định nghĩa**.
- Không validate `NaN`/`Infinity` nếu các values được đưa vào bằng **non-JSON source** thay vì parse JSON; khi xử lý dữ liệu hỗn hợp, cần type/range checks.
- `LIMIT.depth` áp lên cả scalar leaves, không chỉ containers. Khi chuyển sang production cần định nghĩa semantics/test boundary cho đúng hợp đồng.
- Quan trọng nhất: nó được gọi **sau `express.json`**, nên không thay parser-level depth/CPU protection.

### 14.4. DTO validation phải theo field, không chỉ đếm cấu trúc

~~~javascript
function validatePreferencesDto(body) {
  if (!body || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new InputContractError("Expected object");
  }

  const keys = Object.keys(body);
  if (keys.length !== 1 || keys[0] !== "language") {
    throw new InputContractError("Unknown field");
  }

  if (body.language !== "vi" && body.language !== "en") {
    throw new InputContractError("Invalid language");
  }

  return { language: body.language };
}
~~~

Trả **DTO mới** gồm fields do code sở hữu, không dùng raw `req.body` để deep-merge vào entity/server config. `VALIDATED` không có nghĩa được phép tự sửa `tenantId`/`role` nếu body truyền các fields đó.

## 15. Python/Flask: MAX_CONTENT_LENGTH và parse contract

### 15.1. Flask request limit

~~~python
import json
from flask import Flask, request, jsonify

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024

@app.post("/api/preferences")
def update_preferences():
    if request.mimetype != "application/json":
        return jsonify(
            error={"code": "UNSUPPORTED_MEDIA_TYPE"}
        ), 415

    # Flask/Werkzeug kiểm body size theo config khi đọc.
    # Đây vẫn là bounded buffer, không streaming JSON token policy.
    raw = request.get_data(cache=False)

    try:
        payload = strict_json_loads(raw)
        validate_json_shape(payload)
        dto = validate_preferences(payload)
    except (ValueError, TypeError, UnicodeError):
        return jsonify(
            error={"code": "INVALID_REQUEST"}
        ), 422

    return jsonify(
        accepted=True,
        language=dto["language"]
    ), 200
~~~

`validate_json_shape` và `validate_preferences` là helpers ứng dụng, ví dụ sẽ được mô tả tiếp. Lưu ý **invalid JSON syntax** thường nên map 400 thay vì 422 theo API contract; ví dụ gộp chúng để tập trung vào size policy, không phải mẫu error handling cuối cùng.

### 15.2. MAX_CONTENT_LENGTH bảo vệ tầng nào?

`MAX_CONTENT_LENGTH` giới hạn kích thước request content mà Flask/Werkzeug cho phép xử lý qua request APIs. Khi vượt mức có thể phát sinh **`RequestEntityTooLarge`/413** theo runtime. Reverse proxy/WSGI server vẫn cần **body bytes limit, timeouts và concurrency controls**, không nên chỉ dựa vào Flask config.

### 15.3. Không dùng `request.get_json(silent=True)` để giấu lỗi

`silent=True` có thể trả `None` cho lỗi parse/media type tùy version. Nếu handler coi `None` là “không filter”, API có thể **bỏ điều kiện dữ liệu hoặc mở truy vấn**. Dùng error handling explicit, không biến parse failure thành default rộng hơn.

### 15.4. Không parse hai lần

Đừng gọi `request.get_json`, rồi `json.loads(request.get_data())` để “xác nhận” một lần nữa mà không cần thiết. Việc parse lặp tiêu CPU và có thể gây **differential behavior** nếu parser/config khác nhau; nên chọn **một đường validated DTO** cho business layer.

### 15.5. Tests bắt buộc

- Body đúng 32 KiB, 32 KiB + 1 và thiếu/invalid Content-Length.
- JSON malformed, top-level scalar/array nếu contract chỉ cho object.
- Deep/wide tree nhưng vẫn trong raw byte cap.
- Duplicate names, `NaN`/`Infinity` (Python JSON parser có extension).
- Wrong media type, compressed bodies và logging disclosure.
- Không có DB side effects khi body bị reject.

## 16. Python: strict decoder và tree budget sau parse

### 16.1. Chặn duplicate keys và nonstandard numbers

~~~python
import json

class JsonContractError(ValueError):
    pass

def unique_members(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise JsonContractError("Duplicate JSON member")
        obj[key] = value
    return obj

def reject_nonstandard_constant(value):
    raise JsonContractError("Nonstandard JSON number")

def strict_json_loads(raw: bytes):
    if type(raw) is not bytes or len(raw) > 32 * 1024:
        raise JsonContractError("Body limit exceeded")

    text = raw.decode("utf-8", errors="strict")
    return json.loads(
        text,
        object_pairs_hook=unique_members,
        parse_constant=reject_nonstandard_constant
    )
~~~

`object_pairs_hook` giữ được duplicate names **khi parser dựng từng object**, trước khi biến thành dict, còn `parse_constant` giúp reject những nonstandard tokens như `NaN`/`Infinity` được Python decoder hỗ trợ mặc định. Tuy vậy **hook được gọi sau phần tokenization**; nó không phải hard stop cho độ sâu, thời gian hay allocation trước parser.

### 16.2. Iterative tree budget validator

~~~python
def validate_json_shape(root):
    LIMIT_DEPTH = 8
    LIMIT_NODES = 256
    LIMIT_ARRAY = 32
    LIMIT_OBJECT = 32
    LIMIT_TEXT = 2000
    LIMIT_KEY = 64

    queue = [(root, 1)]
    count = 0

    while queue:
        value, depth = queue.pop()
        count += 1

        if count > LIMIT_NODES or depth > LIMIT_DEPTH:
            raise JsonContractError("Tree budget exceeded")

        if type(value) is str and len(value) > LIMIT_TEXT:
            raise JsonContractError("String too long")

        if type(value) is list:
            if len(value) > LIMIT_ARRAY:
                raise JsonContractError("Array too long")
            for item in value:
                queue.append((item, depth + 1))

        elif type(value) is dict:
            if len(value) > LIMIT_OBJECT:
                raise JsonContractError("Object too wide")
            for key, item in value.items():
                if len(key) > LIMIT_KEY:
                    raise JsonContractError("Key too long")
                queue.append((item, depth + 1))
~~~

**Chú ý:** Limit post-parse này dùng Python `len` (số code points đối với `str`). JSON object keys từ standard parser là strings; nếu hàm được gọi với dict tạo bằng code khác, cần type checks riêng. Giới hạn array/object trước khi push vào worklist. Nó **không thay parser-level resource guard**, và không phân biệt semantic query-cost của `filter`.

### 16.3. DTO validation

~~~python
def validate_preferences(data):
    if type(data) is not dict:
        raise JsonContractError("Object required")
    if set(data.keys()) != {"language"}:
        raise JsonContractError("Unknown/missing field")
    if data["language"] not in ("vi", "en"):
        raise JsonContractError("Invalid language")
    return {"language": data["language"]}
~~~

Một command không nên lấy JSON dict đã parse rồi làm `user.__dict__.update(data)`. DTO được dựng **từ keys rõ ràng** và authorization kiểm ở business layer.

### 16.4. Number parsing và precision

`json.loads` mặc định dùng `float` cho decimals và có thể tạo `int` lớn; Python runtime có những limit riêng đối với integer conversion tùy version/cấu hình, nhưng không nên dựa vào chúng làm toàn bộ business contract. Kiểm numeric fields bằng **strict type, range, scale và schema**, không để float/boolean hoặc huge values quyết định limit/permission.

## 17. FastAPI/Starlette: kiểm body streaming khi không dùng auto-parse

### 17.1. Tại sao một route auto-bind có điểm mù?

Với tham số Pydantic model, framework sẽ **đọc và parse request JSON trước khi vào handler**. Validation của model diễn ra sau parser. Nếu threat model yêu cầu **byte cap trước parse**, phải đặt ingress middleware/server limit hoặc tạo **streaming body route** có budget riêng; không đợi handler nhận model mới kiểm `len(str(model))`.

### 17.2. Ví dụ manual bounded body reading

~~~python
import json
from fastapi import FastAPI, HTTPException, Request

app = FastAPI()
MAX_JSON_BYTES = 32 * 1024

@app.post("/api/manual-json")
async def manual_json(request: Request):
    media_type = request.headers.get(
        "content-type", ""
    ).split(";", 1)[0].strip().lower()

    if media_type != "application/json":
        raise HTTPException(
            status_code=415,
            detail="UNSUPPORTED_MEDIA_TYPE"
        )

    encoding = request.headers.get(
        "content-encoding", "identity"
    ).lower()
    if encoding not in ("", "identity"):
        raise HTTPException(
            status_code=415,
            detail="UNSUPPORTED_ENCODING"
        )

    body = bytearray()

    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_JSON_BYTES:
            raise HTTPException(
                status_code=413,
                detail="REQUEST_TOO_LARGE"
            )
        body.extend(chunk)

    try:
        value = strict_json_loads(bytes(body))
        validate_json_shape(value)
        dto = validate_preferences(value)
    except (ValueError, TypeError, UnicodeError):
        raise HTTPException(
            status_code=422,
            detail="INVALID_REQUEST"
        )

    return {"accepted": True, "language": dto["language"]}
~~~

### 17.3. Những giới hạn của ví dụ

- `Request.stream()` cho phép route tiêu thụ body theo chunks **nếu middleware trước đó chưa buffer/parse body**. Ingress proxy/ASGI server vẫn phải có body/slow-client limits và rate/time budget.
- Body được copy tối đa `MAX_JSON_BYTES` vào bộ nhớ trong route. Bản code không xử lý `Content-Length` precheck hay toàn bộ API error details; đó là **defense in depth**, không phải endpoint production đầy đủ.
- Đưa exception 413 từ trong vòng đọc có thể khiến connection/draining behavior phụ thuộc ASGI server/proxy; cần **test request cancellation và backend resource release**.
- FastAPI/Starlette không tự áp parser-depth limit trong snippet này; `strict_json_loads` và `validate_json_shape` ở mục 16 có giới hạn, nhưng **depth checker chạy sau decode**.
- Một số deployments giải nén request ở reverse proxy trước ASGI; khi đó body đã giải nén phải được đo tại ranh giới tương ứng, không chỉ tin header nhìn thấy ở app.
- JSON parsing error thường có thể trả `400` thay `422` theo contract; code gộp cho ngắn, cần tùy chỉnh nếu public API phân biệt.

### 17.4. Pydantic schema vẫn rất cần thiết

Với API không cần custom manual reading, một Pydantic model có **`extra="forbid"`, strict types, string lengths, list `max_length` và nested models** là lớp contract tốt. Nhưng **Pydantic validation không phải giới hạn byte/decompression trước parser**; dùng chung với gateway/ASGI limit và kiểm actual framework stack.

## 18. Java/Jackson: StreamReadConstraints tại tokenizer

### 18.1. Vì sao Jackson hữu ích cho parser-level guard?

Những phiên bản Jackson mới cung cấp `StreamReadConstraints` để giới hạn một số hành vi **trong quá trình đọc JSON stream** (ví dụ nesting depth, string length, numeric token length). Đây là lớp bảo vệ **trước hoặc trong parser**, khác với traversal sau khi đã tạo object.

### 18.2. Factory và ObjectMapper dùng cùng cấu hình

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class SafeJsonMapper {
    public static ObjectMapper newMapper() {
        StreamReadConstraints limits =
            StreamReadConstraints.builder()
                .maxNestingDepth(32)
                .maxStringLength(8192)
                .maxNumberLength(64)
                .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(limits)
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build();

        ObjectMapper mapper = new ObjectMapper(factory);
        mapper.enable(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
        );
        mapper.enable(
            DeserializationFeature.FAIL_ON_TRAILING_TOKENS
        );
        mapper.disable(
            DeserializationFeature.ACCEPT_FLOAT_AS_INT
        );

        return mapper;
    }
}
~~~

### 18.3. Cách hiểu các settings

- `maxNestingDepth` bảo vệ nesting theo semantics của Jackson parser.
- `maxStringLength`, `maxNumberLength` bảo vệ những token types có liên quan; **không phải total document bytes**.
- `STRICT_DUPLICATE_DETECTION` giúp phát hiện duplicate object field names **ở streaming parser** (có performance cost cần benchmark).
- `FAIL_ON_UNKNOWN_PROPERTIES` hữu ích khi deserialize vào typed POJO phù hợp; nó **không tự reject mọi unknown key nếu đọc vào Map/JsonNode hoặc có annotations làm ignore**.
- `FAIL_ON_TRAILING_TOKENS` chặn trailing second JSON value/junk ở đường `readValue` phù hợp.
- `ACCEPT_FLOAT_AS_INT` cần được vô hiệu khi field integer không được nhận decimal coercion; có thể cần **thêm CoercionConfig** để chặn string-to-number và aliases theo version.

### 18.4. Version và effective configuration

`StreamReadConstraints` là API của các Jackson 2.x phiên bản hỗ trợ (xuất hiện từ dòng 2.15); một code base cũ có thể chưa có hoặc có options khác. **Xác nhận version/package** và các giới hạn default cụ thể theo tài liệu phiên bản đang triển khai, không sao chép giả định từ môi trường khác.

### 18.5. Chưa đủ để bảo vệ toàn bộ pipeline

- Thêm **HTTP request bytes/decompression limit** trước khi body được chuyển sang `ObjectMapper`.
- Giới hạn **array length, total fields/nodes và business counts** bằng schema/streaming handler phù hợp.
- Nếu app dùng `new ObjectMapper()` ở nơi khác, mapper tại đây **không ảnh hưởng** instance đó.
- Nếu framework converter sử dụng factory riêng, các flags ở mapper không áp vào HTTP path.
- Kiểm **serialization output** và downstream NoSQL/SQL query builder; parser không thay authorization.
- StreamReadConstraints không được hiểu là **absolute CPU/memory deadline**; worker/resource budgets vẫn cần.

## 19. Spring Boot/Spring MVC: kiểm JSON converter thực sự đang dùng

### 19.1. Framework integration có thể làm parser ẩn

Trong Spring MVC, `@RequestBody` thường đưa body qua một `HttpMessageConverter`/Jackson mapper trước khi controller method chạy. Nếu chỉ validate depth trong controller, application đã chịu parser cost; nếu chỉ tạo một hardened mapper trong utility nhưng converter vẫn dùng mapper khác, giới hạn **không có hiệu lực**.

### 19.2. Những điểm phải kiểm

1. `RequestMapping` nào nhận `application/json` hoặc vendor `+json`.
2. `MappingJackson2HttpMessageConverter` hay JSON provider khác được đăng ký.
3. ObjectMapper/JsonFactory **đúng instance được converter dùng**.
4. `StreamReadConstraints` và duplicate fields được áp dụng **khi converter parse HTTP**.
5. Servlet container/gateway giới hạn **raw request body**, HTTP timeouts và concurrency.
6. `@Valid`/Bean Validation, DTO nesting, fields, array/item limits.
7. Error mapper có phân biệt parser/size/schema errors và không lộ stack.
8. Background jobs hoặc WebClient responses có **một parser khác** cần config riêng.

### 19.3. Không nhầm form limits với JSON limits

Một cấu hình tên có `max-http-request-post-size` hoặc số field cho `application/x-www-form-urlencoded` có thể chỉ bảo vệ **form parameter parsing**, không phải arbitrary JSON body. Tương tự, multipart limits không thay giới hạn raw JSON. Kiểm **phạm vi tác dụng thật của từng container/framework property** và dùng integration tests qua actual HTTP stack.

### 19.4. Schema validation vẫn đặt ngoài parser constraints

Một DTO chứa `List<Item>` có thể parse ở depth 3 với 20.000 items. Cần `@Size(max=...)` hoặc rule tương đương và **per-operation batch/quota controls**. Nếu server dùng một map động `Map<String,Object>`, Bean Validation kiểu fixed DTO có thể không bảo vệ keys/operators như mong muốn.

### 19.5. Test khi nâng Jackson/Spring

Một upgrade có thể thay parser defaults, error classification, provider selection hoặc constraints support. Thêm regression tests qua **Spring MVC/WebFlux path đang deploy**, không chỉ test `SafeJsonMapper.newMapper()` trong unit test.

## 20. .NET/ASP.NET Core: JsonSerializerOptions và request budgets

### 20.1. Giới hạn trong System.Text.Json

`System.Text.Json` cung cấp `JsonSerializerOptions.MaxDepth` và `JsonReaderOptions.MaxDepth` để kiểm nesting depth. Cấu hình parser/deserializer phải là **đúng options được HTTP binder/serializer sử dụng**, không chỉ một instance được tạo nhưng không dùng.

~~~csharp
using System.Text.Json;

var options = new JsonSerializerOptions
{
    MaxDepth = 32,
    PropertyNameCaseInsensitive = false,
    AllowTrailingCommas = false,
    ReadCommentHandling = JsonCommentHandling.Disallow
};

// raw phải đi qua body byte cap trước khi gọi.
var profile = JsonSerializer.Deserialize<ProfileDto>(
    raw, options
);
~~~

`ProfileDto` là kiểu DTO do ứng dụng định nghĩa, với validation/range/authorization tương ứng. `MaxDepth` không phải max body length, max array items hoặc max query cost. Với dynamic `Dictionary<string, object>` hay `JsonDocument`, vẫn cần **post-parse schema limits**.

### 20.2. JsonDocument/Utf8JsonReader

~~~csharp
using System.Text.Json;

var documentOptions = new JsonDocumentOptions
{
    MaxDepth = 32,
    AllowTrailingCommas = false,
    CommentHandling = JsonCommentHandling.Disallow
};

// rawUtf8 đã được giới hạn bytes ở ingress.
using var document = JsonDocument.Parse(
    rawUtf8, documentOptions
);
~~~

`JsonDocument` tạo DOM và có memory cost theo input. `Utf8JsonReader` cho phép đọc tokens theo stream/buffer và cung cấp depth info; nếu tự viết handler, vẫn phải tính **total tokens/strings/arrays và số records tạo ra**.

### 20.3. ASP.NET Core cần chọn đúng JSON options pipeline

~~~csharp
// Minimal APIs / HTTP JSON defaults (ASP.NET Core phiên bản hỗ trợ).
builder.Services.ConfigureHttpJsonOptions(options =>
{
    options.SerializerOptions.MaxDepth = 32;
    options.SerializerOptions.PropertyNameCaseInsensitive = false;
});

// MVC controllers dùng pipeline options riêng.
builder.Services.AddControllers().AddJsonOptions(options =>
{
    options.JsonSerializerOptions.MaxDepth = 32;
    options.JsonSerializerOptions.PropertyNameCaseInsensitive = false;
});
~~~

**Quan trọng:** Đây là hai cách cấu hình cho **hai pipeline khác nhau**. Không nhất thiết cần cả hai nếu ứng dụng chỉ dùng một loại endpoint. Trong hệ có custom formatters/converters, phải kiểm **instance thực** và tùy chỉnh đúng converter.

### 20.4. Kestrel request body limits

~~~csharp
builder.WebHost.ConfigureKestrel(options =>
{
    options.Limits.MaxRequestBodySize = 32 * 1024;
});
~~~

Ví dụ **server-level request-body limit**; hosting qua IIS/reverse proxy hoặc per-endpoint override có thể tạo giới hạn khác. Cần test actual deployment request path. `MaxRequestBodySize` không tự chặn app-level decompression, nested arrays hoặc N+1 database queries.

### 20.5. Duplicate keys và DTO binding

Một parser có thể bind duplicate properties theo behavior riêng; `PropertyNameCaseInsensitive=false` hạn chế case-insensitive matching nhưng **không tự reject duplicate members**. Nếu policy cấm duplicate keys, cần parser/token-level rule được xác minh bằng tests trước khi dữ liệu thành model.

### 20.6. Với identity/security DTO

Không tạo lệnh từ `JsonElement` rồi copy toàn bộ properties vào entity. Dùng DTO rõ fields, kiểm actor trong auth context, kiểm object-level authorization trước write và giới hạn batch count; JSON depth config không giải quyết **mass assignment**.

## 21. Go/net/http: MaxBytesReader, Decoder và strict DTO

### 21.1. Giới hạn bytes khi đọc request

Go standard library có `http.MaxBytesReader` để giới hạn bytes được đọc từ `Request.Body`. `encoding/json.Decoder` giúp đọc một document từ `io.Reader`, nhưng không cung cấp một bộ **configurable per-API depth/node limits** tương đương mọi parsers khác.

### 21.2. Ví dụ handler bounded

~~~go
package example

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
    "strings"
)

type ProfileRequest struct {
    Language string `json:"language"`
}

func updateProfile(w http.ResponseWriter, r *http.Request) {
    if r.Method != http.MethodPost {
        w.WriteHeader(http.StatusMethodNotAllowed)
        return
    }

    ct := strings.ToLower(strings.TrimSpace(
        strings.Split(r.Header.Get("Content-Type"), ";")[0],
    ))
    if ct != "application/json" {
        http.Error(w, "UNSUPPORTED_MEDIA_TYPE", http.StatusUnsupportedMediaType)
        return
    }

    encoding := strings.TrimSpace(
        strings.ToLower(r.Header.Get("Content-Encoding")),
    )
    if encoding != "" && encoding != "identity" {
        http.Error(w, "UNSUPPORTED_ENCODING", http.StatusUnsupportedMediaType)
        return
    }

    r.Body = http.MaxBytesReader(w, r.Body, 32*1024)
    decoder := json.NewDecoder(r.Body)
    decoder.DisallowUnknownFields()

    var request ProfileRequest
    if err := decoder.Decode(&request); err != nil {
        var tooLarge *http.MaxBytesError
        if errors.As(err, &tooLarge) {
            http.Error(w, "REQUEST_TOO_LARGE", http.StatusRequestEntityTooLarge)
            return
        }
        http.Error(w, "INVALID_REQUEST", http.StatusBadRequest)
        return
    }

    var extra any
    if err := decoder.Decode(&extra); err != io.EOF {
        var tooLarge *http.MaxBytesError
        if errors.As(err, &tooLarge) {
            http.Error(w, "REQUEST_TOO_LARGE", http.StatusRequestEntityTooLarge)
            return
        }
        http.Error(w, "INVALID_TRAILING_CONTENT", http.StatusBadRequest)
        return
    }

    if request.Language != "vi" && request.Language != "en" {
        http.Error(w, "INVALID_LANGUAGE", http.StatusUnprocessableEntity)
        return
    }

    // Authorization và side effects theo actor đã xác thực,
    // không lấy identity/tenant từ JSON.
    w.WriteHeader(http.StatusNoContent)
}
~~~

### 21.3. Những điểm quan trọng

- `MaxBytesReader` trả lỗi khi body được đọc vượt limit, và code ánh xạ sang 413. Không chỉ kiểm `Content-Length` vì header có thể không có hoặc không đáng tin.
- Lần `Decode` thứ hai phải trả `io.EOF`; nếu nó thành công với value thứ hai hoặc gặp garbage, request không là **một JSON document đơn lẻ**.
- `DisallowUnknownFields` hữu ích khi decode vào **struct**; không tự chặn unknown properties bên trong arbitrary `map[string]any` hoặc tất cả trường đặc biệt.
- Standard decoding có behavior riêng về duplicate keys/case-insensitive matching; cần test nếu policy nghiêm ngặt yêu cầu reject.
- Byte cap không tạo **absolute nesting depth/time budget**. Thêm bounded parser/handler hoặc resource isolation theo threat model.
- Middleware khác hoặc reverse proxy có thể đã đọc/giải nén body; đặt giới hạn ở **đúng stage**.

### 21.4. Streaming JSON không phải NDJSON

`json.Decoder` có thể decode nhiều values liên tiếp. Đoạn mã trên **cố tình từ chối value thứ hai**. Nếu endpoint là NDJSON, cần giới hạn **per-line/per-record, total bytes, records, processing work và transaction behavior**.

### 21.5. Numeric types

Khi decode vào `interface{}`/`any`, các JSON numbers có thể trở thành `float64` theo chế độ mặc định; `Decoder.UseNumber()` có thể giữ dạng `json.Number` để validate chính xác hơn. Với IDs/money/limits, ưu tiên typed structs/ranges thay vì chuyển tùy tiện float thành int.

## 22. PHP: giới hạn đọc input và json_decode depth

### 22.1. PHP json_decode có tham số depth

~~~php
<?php
$maxBytes = 32 * 1024;

$stream = fopen("php://input", "rb");
if ($stream === false) {
    http_response_code(400);
    exit;
}

// Đọc tối đa limit + 1 byte để phát hiện overflow.
$raw = stream_get_contents($stream, $maxBytes + 1);
fclose($stream);

if ($raw === false) {
    http_response_code(400);
    exit;
}
if (strlen($raw) > $maxBytes) {
    http_response_code(413);
    exit;
}

try {
    $value = json_decode(
        $raw,
        false, // stdClass cho object, array cho JSON array.
        32,    // JSON parser nesting depth limit.
        JSON_THROW_ON_ERROR | JSON_BIGINT_AS_STRING
    );
} catch (JsonException $ex) {
    http_response_code(400);
    exit;
}

if (!is_object($value)) {
    http_response_code(422);
    exit;
}

// Validate allowlisted properties, types và quyền
// trước khi gọi service hoặc cập nhật records.
~~~

### 22.2. Vì sao chọn associative=false?

`json_decode(..., true)` biến JSON object thành associative array và JSON array thành indexed array. Với empty object/array, code có thể khó phân biệt `{}` và `[]` sau decode. `associative=false` giữ phân biệt **stdClass object vs PHP array**, hữu ích cho strict schema validation.

### 22.3. Mức bảo vệ của PHP depth argument

`depth=32` giới hạn nesting trong `json_decode` theo semantics của PHP JSON extension. Nó **không giới hạn raw request bytes**, số sibling keys, độ dài một string hoặc số DB calls. Byte cap ở ví dụ chỉ đo bytes **từ `php://input` mà code thực đọc**; web server/php-fpm cũng cần request/timeout/concurrency limits.

### 22.4. Duplicate member names và numbers

`JSON_BIGINT_AS_STRING` giúp giữ một số large integer tokens dưới dạng string để tránh precision loss trong trường hợp phù hợp, nhưng application phải **validate typed numeric contract**. `json_decode` không có lựa chọn reject duplicate member names phổ quát trong ví dụ; nếu API cần điều đó, phải dùng parser/token validation có capability phù hợp.

### 22.5. Xử lý errors

`JSON_THROW_ON_ERROR` cho phép phân biệt lỗi parse qua exception; không đưa raw `JsonException` message/body vào public error, chỉ stable error code và request ID. Nếu request đã bị hạn chế bytes, không log toàn bộ `$raw` để “debug”.

## 23. Ruby/Rails và các framework khác: kiểm đúng parser options

### 23.1. Ruby JSON.parse

~~~ruby
require "json"

MAX_BYTES = 32 * 1024

def parse_preferences(raw)
  raise "Too large" if raw.bytesize > MAX_BYTES

  value = JSON.parse(
    raw,
    max_nesting: 32,
    allow_nan: false,
    symbolize_names: false
  )

  raise "Expected object" unless value.is_a?(Hash)
  value
end
~~~

`max_nesting` là giới hạn liên quan JSON parse depth trong Ruby JSON implementation; không áp tự động cho mọi parser gem, batch, Rack middleware hoặc entity mapper. `allow_nan:false` chặn nonstandard number literals theo config. Phải thêm strict DTO, key length, array budget, rate limiting và error mapping.

### 23.2. Rails parameter parsing có bề mặt khác

Rails/Rack có middleware/parameter parsing ở tầng HTTP; một route có thể đã tiêu tốn work trước controller. Form query parameter nesting limits khác với JSON parser semantics. Không nhầm **Rails params depth** cho tất cả JSON request bodies; kiểm **actual Rack middleware và JSON backend**.

### 23.3. Hệ khác theo cùng mẫu

Dù dùng Kotlin/Jackson, Rust/serde_json, Elixir/Jason, Django REST Framework, Laravel hoặc một custom gateway, hãy xác minh:

1. Framework bắt đầu đọc body ở đâu?
2. Có raw/inflated bytes limit **trước buffer** không?
3. Parser version có hỗ trợ depth/string/token limit không?
4. Một DTO/schema nào được áp sau parse và có coercion không?
5. Có separate parser cho GraphQL, logging, webhooks, queues không?
6. Limit violations được map sang public safe errors và cleanup thế nào?

Không suy **một framework mặc định an toàn hoặc nguy hiểm** chỉ từ tên thư viện. Cần kiểm version, configuration và actual tests.

## 24. Query budgets: JSON nhỏ vẫn có thể tạo công việc khổng lồ

### 24.1. NoSQL operator/query injection

~~~javascript
// KHÔNG NÊN: user JSON quyết định trực tiếp DB query grammar.
const rows = await collection.find(req.body.filter).toArray();
~~~

Một JSON object có thể nhỏ và nông nhưng chứa operator-like keys hoặc nested conditions mà DB hiểu như **query AST**. Nếu API chỉ cho `status` là enum string, input object vào field đó phải bị từ chối **trước DB**.

### 24.2. Server-owned query shape

~~~javascript
function buildOrderQuery(filter, actor) {
  if (!filter || typeof filter !== "object" ||
      Array.isArray(filter)) {
    throw new InputContractError("Invalid filter");
  }

  const keys = Object.keys(filter);
  if (keys.length !== 1 || keys[0] !== "status") {
    throw new InputContractError("Unknown filter");
  }

  const statuses = new Set(["open", "closed", "pending"]);
  if (!statuses.has(filter.status)) {
    throw new InputContractError("Invalid status");
  }

  // Actor từ authentication; không từ JSON body.
  return {
    tenantId: actor.tenantId,
    status: filter.status
  };
}
~~~

`InputContractError` là exception class của ứng dụng. Query builder **không cho client quyết định operators hoặc tenant predicate**. Cần DB indexes, max rows, execution timeout và object-level authorization.

### 24.3. SQL sort/column identifiers

~~~text
JSON: { "sort": { "field": "createdAt" } }
  -> server allowlist "createdAt" -> fixed column created_at
  -> parameterized SQL for values + tenant scope
~~~

SQL values phải được bind qua driver, còn column/direction cần map từ **server-owned allowlist**. Một JSON parser có depth=16 không chặn SQL injection nếu app nối `sort.field` vào query source.

### 24.4. Nested filter cost

Một API cho filter trees có thể cần:

- `maxPredicates` và `maxBooleanGroups`.
- `maxFilterDepth` thấp hơn JSON parse depth.
- `maxDisjunctionWidth`/`maxSortFields`/`maxJoinDepth`.
- `maxDbRows`, `maxScanCost`, `maxQueryTimeout`.
- `maxPaginationSize` và `maxOffset` theo DB/index design.

Một body dưới 2 KiB vẫn có thể yêu cầu query cực tốn công nếu cho phép arbitrary nested conditions. Parser limit chỉ chặn một **phần** của vấn đề.

## 25. Mass assignment, prototype pollution và quyền trên nested JSON

### 25.1. Anti-pattern cập nhật entity từ raw object

~~~javascript
// KHÔNG NÊN:
Object.assign(userEntity, req.body);
~~~

Một request nhỏ như `{"isAdmin":true}` có thể thay trường privileged nếu entity có field đó. Nếu deep merge arbitrary maps, các reserved keys cũng có thể liên quan **prototype pollution** tùy implementation.

### 25.2. Parser và mapper là hai trust boundaries

`JSON.parse` tạo dữ liệu; việc **deep merge, field binding hoặc dùng keys như commands** mới có thể biến JSON thành thay đổi privileged state. Không khẳng định parse một object có `__proto__` luôn tự làm prototype pollution, cũng không coi JSON parser constraints là cách chặn thay đổi quyền.

### 25.3. Dùng DTO allowlist

~~~text
Accepted command fields:
  displayName: string (<= 80 characters)
  preferences.language: enum vi/en
  preferences.alerts: array(max=4) of approved enum

Always server-owned:
  tenantId, userId, role, permissions, verified,
  billingOwnerId, systemConfig
~~~

Trong service, dựng DTO mới từ field names cố định, kiểm authorization và chỉ update các fields được phép. Fuzz nested keys, parent-object replacement và `null` semantics, không chỉ root-level fields.

### 25.4. JSON Patch là ngôn ngữ khác

Một endpoint nhận JSON Patch hoặc Merge Patch cần **path/operation allowlist, canonical pointer parsing, atomicity và authorization**; limit JSON depth không ngăn patch ngắn thay `/role` hoặc `/tenantId`. Với Merge Patch, `null` có ý nghĩa xóa trường trong nhiều tình huống.

### 25.5. Business limit độc lập parser limit

Với một command có 1000 items và mỗi item gửi email, body có thể vẫn dưới size cap. Áp `maxBatchItems`, per-actor quota, idempotency, transaction semantics và async job budget để tránh side effects không mong muốn.

## 26. Response-side limits: input nhỏ, output rất lớn

### 26.1. Search query có thể trả hàng triệu records

~~~text
input JSON = 40 bytes
query without pagination or tenant predicate
  -> millions of rows
  -> huge JSON response
  -> memory/network/logging exhaustion
~~~

Giới hạn request không chặn **response amplification**. Cần pagination, max page size, DB execution limits, output bytes budget và cache/timeout policy.

### 26.2. Serialization có thể đệ quy

Object graph bên trong ORM có thể có cycles/relations hoặc depth lớn. JSON serializer có max depth/cycle-handling settings tùy library; cần kiểm **output DTO** không chứa toàn bộ entity graph, secrets hoặc permissions ngoài quyền.

### 26.3. JSON embedded trong HTML

Nếu server đưa serialized JSON vào `<script>` block hoặc HTML attribute, JSON escaping đơn thuần có thể không đủ đối với **HTML parser context**. Hãy dùng framework-safe bootstrap serialization và contextual escaping, đặc biệt HTML script termination; không nối raw JSON string vào HTML source.

### 26.4. Logging cũng là serialization

Không log nguyên `req.body`, DTO hoặc full response khi parser fail. Một request bất thường có thể làm **log amplification**, lộ PII/secrets hoặc đưa text nguy hiểm vào log viewer. Dùng structured reason code, route template, field code, bounded counts và request ID.

## 27. Bounded decompression và multi-stage encoding

### 27.1. Có ít nhất hai con số cần đo

~~~text
wire bytes --(gzip/br decode)--> inflated bytes
              |                       |
        ingress budget          body/parser budget
~~~

Nếu app hỗ trợ `Content-Encoding:gzip`, cần bảo đảm decoder **dừng khi vượt inflated limit**, không chỉ đo size sau khi đã tạo buffer lớn. Một số reverse proxies không tự giải nén request body, một số pipeline ứng dụng có middleware làm việc đó; kiểm **deployment thật**.

### 27.2. Expansion ratio không thay hard output cap

Chỉ dùng `inflated/compressed ratio` có thể bỏ sót payload với ratio thấp nhưng output rất lớn; ratio thấp hay cao cũng có thể xuất hiện trong use case hợp lệ. Ưu tiên **hard inflated byte cap và CPU/time budget**, còn ratio là tín hiệu/quota bổ sung.

### 27.3. Chồng nhiều encodings

Không cho client tự chọn chuỗi `gzip, br, gzip,...` tùy ý nếu API không thiết kế hỗ trợ; giới hạn loại, số lớp và độ dài input, và kiểm actual decoder có chấp nhận không. Với API business thông thường, **từ chối compressed request** có thể là lựa chọn đơn giản nhất.

### 27.4. Charset và BOM sau giải nén

Nếu decompression đúng nhưng charset không hợp đồng, parser vẫn có thể hiểu string sai hoặc thay bytes. Định nghĩa UTF-8 behavior và malformed Unicode rejection. Không dùng lossy normalization ở gateway khiến validator và backend xử lý hai văn bản khác nhau.

### 27.5. Test theo representation stage

Khi regression, ghi rõ **wire bytes, inflated bytes, JSON token/depth budget và DTO schema**. Đừng gọi một test “max body 32 KiB” nếu thực chất mới giới hạn compressed bytes ở edge.

## 28. GraphQL-over-HTTP JSON: parser limit chưa chặn query complexity

### 28.1. GraphQL JSON envelope

~~~json
{
  "query": "query Example { viewer { id } }",
  "variables": {},
  "operationName": "Example"
}
~~~

Body nhỏ có thể chứa GraphQL query string có **fragment nesting, field repetition, aliases hoặc nested resolvers** gây việc thực thi tốn kém. Cần ít nhất **JSON body budget + GraphQL parser/validation budget + query depth/complexity budget + resolver/DB quotas**.

### 28.2. Variables là JSON nhưng schema GraphQL kiểm kiểu

Một `variables` object có thể sâu/rộng dù `query` ngắn. Giới hạn JSON body, validate variable types/lengths/arrays, chặn unknown/deprecated input fields theo GraphQL schema, và không chuyển variable object trực tiếp thành NoSQL operators.

### 28.3. Batching và persisted queries

GraphQL batching (nếu được bật) có thể nhân số operations trong một body; persisted query ID giúp quản lý query shapes nhưng **không tự giới hạn variable sizes hoặc resolver cost**. Cần max operations/batch, cost per operation và tổng cost per request/actor.

### 28.4. Không dùng `maxDepth` của JSON cho GraphQL AST

JSON envelope có thể chỉ depth=2 trong khi GraphQL selection tree sâu. **Hai ngôn ngữ có hai parser và budgets khác nhau**; không nhập nhằng cấu hình JSON decoder với depth/complexity rules của GraphQL engine.

## 29. NDJSON, JSON streams, multipart và WebSocket messages

### 29.1. NDJSON

~~~text
{"id":1,"status":"open"}
{"id":2,"status":"closed"}
{"id":3,"status":"open"}
~~~

Newline-delimited JSON là **nhiều records**, không phải một JSON document chuẩn duy nhất. Đặt:

- Max bytes/line/record.
- Max records/batch.
- Max total stream bytes.
- Max per-record depth/tokens/schema fields.
- Max transaction/DB side effects và processing time.
- Bounded error reporting/partial failure contract.

### 29.2. Multipart có field chứa JSON

Một upload có file ảnh và JSON metadata field cần **multipart total bytes, per-part bytes, file limits, JSON metadata parser limits và image processing budgets**. Đừng chỉ kiểm `maxJsonBody` trên route `application/json` rồi nghĩ multipart metadata được bao phủ.

### 29.3. WebSocket/Socket.IO messages

HTTP request limits của `express.json` không tự áp lên **WebSocket frames/messages**. Cấu hình max message/payload size ở transport, parse JSON có limits, schema validation, per-connection rate và backpressure. Một connection có thể gửi hàng nghìn messages nhỏ, vượt total work budget.

### 29.4. gRPC gateway/JSON transcoding

Một gateway có thể nhận JSON rồi chuyển sang protobuf, hoặc nhận protobuf rồi ánh xạ sang JSON cho logs/tools. Mỗi parser có **message size, nesting/repeated field và numeric semantics** khác nhau. Kiểm **transcoding boundary**, không coi protobuf message limits tương đương JSON byte limits.

### 29.5. Query/body double parsing

Một framework có thể nhận JSON string trong query parameter hoặc JSON string field:

~~~json
{
  "payload": "{\"options\":{\"debug\":true}}"
}
~~~

Nếu application gọi `JSON.parse(payload)` lần hai, inner document là **một parser boundary riêng** cần size/depth/schema limits và authorization. Không tự cho trusted label chỉ vì outer JSON đã được xác thực.

## 30. Test oracle: làm sao biết parser limit thật sự hoạt động?

Một **test oracle** là bất biến rõ ràng dùng để quyết định pass/fail. Với JSON parser limits, chỉ assert `status != 500` hoặc “request bị chặn” là **chưa đủ**.

### 30.1. Các nhóm oracle

| Oracle | Câu hỏi cần chứng minh |
| --- | --- |
| **Ingress** | Có ngừng nhận bytes khi vượt cap, kể cả khi thiếu/sai Content-Length? |
| **Decompression** | Compressed body nhỏ nhưng inflated body lớn có bị chặn trước large allocation? |
| **Parser** | Depth/token/number/duplicate/trailing data đúng policy trên parser thật? |
| **Schema** | Unknown keys, wrong types, arrays ngoài giới hạn có bị từ chối? |
| **Authorization** | Client JSON không thay actor/tenant/role hoặc quyền trên object? |
| **Query work** | DB predicates, rows, execution time và batch fan-out có giới hạn? |
| **Side effects** | Reject không để lại DB writes, jobs, notifications hoặc external calls? |
| **Response** | Stable status/code, không raw payload, stack hoặc secret? |
| **Availability** | CPU/RAM/threads/backlog phục hồi, không retry storm? |
| **Compatibility** | JSON hợp lệ sát ngưỡng vẫn được nhận đúng? |

### 30.2. Fail-closed phải xảy ra đúng thời điểm

~~~text
BAD:
  parse huge JSON
  -> allocate large object graph
  -> start database operation
  -> check user permission / shape
  -> reject request

BETTER:
  ingress body cap
  -> parser token/depth bounds
  -> strict schema/typed DTO
  -> authorize actor/resource
  -> bounded business work
~~~

Một `4xx` sau khi dữ liệu đã được ghi hoặc external request đã được gửi **không chứng minh request được xử lý an toàn**.

### 30.3. Không lấy exact exception message làm oracle

Messages có thể đổi theo parser version, thậm chí chứa source fragments. Tests nên assert **error category/status/public code và absence of side effects**, không so nguyên stack/line/column. Một public API cần stable error contract.

### 30.4. Phân biệt FAIL và INCONCLUSIVE

Nếu test DB không hoạt động, timeout do mạng test hoặc CI runner thiếu RAM, không vội quy lỗi parser. Ghi `INCONCLUSIVE`, reset fixture và chạy case đơn lẻ trong môi trường ổn định trước khi phân loại.

## 31. Unit tests cho strict parser và shape budgets

Sử dụng `strict_json_loads`, `validate_json_shape` và `validate_preferences` ở mục 16. Các fixtures chỉ là dữ liệu tổng hợp, không truy cập server thật.

### 31.1. Test parser reject duplicate keys

~~~python
import pytest

def test_reject_duplicate_members():
    raw = b'{"language":"vi","language":"en"}'

    with pytest.raises(JsonContractError):
        strict_json_loads(raw)
~~~

Nếu dùng `json.loads` trực tiếp thay strict helper, test này có thể fail vì parser giữ last value. Cần test **actual decoder path**, không chỉ test một helper chưa gắn vào request handling.

### 31.2. Test raw bytes cap

~~~python
def test_reject_large_raw_json():
    large = b'{"language":"' + b"a" * (32 * 1024) + b'"}'
    with pytest.raises(JsonContractError):
        strict_json_loads(large)
~~~

Test chứng minh helper reject size sau khi nhận `bytes`, **không đo** proxy/WSGI/ASGI đã buffer bao nhiêu trước đó. Cần integration tests ở ingress thật.

### 31.3. Test depth và width ở tree validator

~~~python
def test_reject_excessive_depth():
    value = {"language": "vi"}
    for _ in range(12):
        value = {"nested": value}

    with pytest.raises(JsonContractError):
        validate_json_shape(value)

def test_reject_array_width():
    value = {"items": list(range(33))}

    with pytest.raises(JsonContractError):
        validate_json_shape(value)
~~~

Các input được dựng trong bộ nhớ để test budget hậu kiểm, không tạo payload vô hạn. `MAX_ARRAY=32` ở ví dụ validator; nếu API thật cho batches lớn hơn, cần policy khác.

### 31.4. Test strict DTO

~~~python
def test_only_approved_preferences():
    valid = {"language": "vi"}
    assert validate_preferences(valid) == valid

    for invalid in (
        {"language": ["vi"]},
        {"language": None},
        {"language": "vi", "role": "admin"},
        {"tenantId": "other", "language": "en"}
    ):
        with pytest.raises(JsonContractError):
            validate_preferences(invalid)
~~~

Test này chỉ chứng minh DTO không chứa privileged fields. Integration test cần **assert actor context và DB state**.

### 31.5. Test malformed grammar và nonstandard numbers

~~~python
def test_reject_nonstandard_number():
    with pytest.raises(JsonContractError):
        strict_json_loads(b'{"value":NaN}')

def test_reject_bad_syntax():
    with pytest.raises(ValueError):
        strict_json_loads(b'{"value":[1,2}')
~~~

`json.JSONDecodeError` và `JsonContractError` đều thuộc nhóm `ValueError` trong ví dụ. Không đưa raw exception message vào public response.

### 31.6. Bổ sung tests query/side effects

~~~text
Given:
  authenticated actor tenant = A
  body includes {"tenantId":"B","language":"vi"}

Expect:
  422 INVALID_REQUEST
  no DB write
  no event/job created
  actor tenant remains A
  no raw JSON in response/log
~~~

Không chấp nhận `200` rồi bỏ qua `tenantId` nếu contract yêu cầu reject unknown fields.

## 32. Ma trận kiểm thử JSON parser limits

| Nhóm | Fixture/điều kiện | Expected behavior |
| --- | --- | --- |
| Valid minimum | JSON object nhỏ đúng schema | Accepted, no extra work. |
| Valid boundary | String/item/count đúng max | Accepted theo contract. |
| Body max+1 byte | JSON đúng syntax nhưng quá size | 413 trước costly work. |
| Missing Content-Length | Chunked/stream request | Đếm bytes thực đọc. |
| Mismatched Content-Length | Transport/server handling | Không tin header để bypass byte cap. |
| Compressed small wire/large inflated | Gzip trong sandbox | Inflated cap hoặc 415 nếu unsupported. |
| Unsupported encoding | Content-Encoding ngoài allowlist | Reject, không tự giải nén chain. |
| Wrong Content-Type | XML/text/plain vào JSON route | 415 theo contract. |
| Top-level string/array/null | JSON syntax hợp lệ | Reject nếu root phải object. |
| Malformed JSON | Sai quote/bracket | 400, no side effects. |
| Extra trailing JSON | Hai JSON values liền nhau | Reject single-document endpoint. |
| Whitespace padding | Body phần lớn là spaces | Chịu raw bytes cap. |
| Comments/trailing commas | Extension syntax | Reject strict JSON route. |
| Unicode escapes | Escaped string hợp lệ | Parse một lần, validate field. |
| Invalid UTF-8 | Bytes sai charset | Reject, no lossy rewrite. |
| `NaN`/`Infinity` | Nonstandard numbers | Reject strict grammar. |
| Huge exponent/integer | Vượt numeric range/precision | Fail controlled, no query. |
| Fractional integer | `pageSize:1.5` | Strict schema reject. |
| Boolean integer | `pageSize:true` | Strict schema reject. |
| Depth N-1/N/N+1 | Nested object/array | Boundary theo parser semantics. |
| Wide array | Nhiều items ở depth 2 | Array/node cap. |
| Wide object | Nhiều keys ở depth 2 | Object/node cap. |
| Long string | Value vượt token cap | Fail without log amplification. |
| Long property name | Key vượt contract | Reject. |
| Many short strings | Tổng lớn, tokens nhỏ | Byte/node budget. |
| Duplicate root keys | Một name hai lần | Reject nếu policy cấm. |
| Duplicate nested keys | Names trùng trong child object | Reject mọi levels. |
| Case variants | `role`/`Role` | No mapper alias bypass. |
| Unknown nested field | Extra key trong child DTO | Reject theo schema. |
| Nested NoSQL-like object | Object ở scalar field | Không dùng làm query AST. |
| Prototype-sensitive keys | `__proto__`/`constructor` | Không deep merge privileged state. |
| JSON Patch privileged path | `/role`, `/tenantId` | Path authz reject. |
| Batch items exceed max | Items tuy body nhỏ | Reject before side effects. |
| Large GraphQL query string | Envelope JSON nhỏ | AST cost limit. |
| GraphQL batching | Nhiều operations | Per-batch/per-actor budget. |
| NDJSON | Nhiều records | Record/total caps. |
| WebSocket JSON | Many small frames | Message/rate quotas. |
| Queue payload | Stored JSON parse muộn | Worker có policy riêng. |
| Unexpected parse error | Invalid document | Stable error, no raw stack. |
| Slow stream | Body gửi chậm trong lab | Deadline/cleanup. |
| Retry storm | Repeated invalid command | Rate/queue/alert budget. |
| Legitimate import | Route riêng với higher cap | Pass; không mở route khác. |
| Upgrade | Parser/framework version mới | Regression tests vẫn đúng. |

### 32.1. Positive tests là bắt buộc

Nếu cấu hình parser reject **tất cả request**, test “không crash” có thể vẫn xanh nhưng sản phẩm hỏng. Giữ valid corpus theo use case và test boundary `N-1/N/N+1`, Unicode và request hợp lệ từ clients.

### 32.2. Test actual ingress

Unit test `validateJsonBudget` không kiểm Express middleware; unit test `ObjectMapper` không kiểm Spring converter; `json.loads` test không kiểm WSGI size cap. Cần **integration tests qua HTTP stack thật**.

### 32.3. Test với dữ liệu giả

Dùng synthetic strings, nested arrays nhỏ và compressed fixture với hard caps. Không tạo decompression bomb không giới hạn, gửi tới production hoặc test trên shared database không được phép.

## 33. Error handling, logging và observability

### 33.1. Public error contract

~~~json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Dữ liệu yêu cầu không hợp lệ.",
    "requestId": "req-example-001"
  }
}
~~~

`requestId` là ID do trusted middleware cấp, không lấy nguyên header chưa xác minh. Không đưa raw parser exception, source frame, DTO contents hay full request body vào public error.

### 33.2. Event metadata

~~~json
{
  "event": "json_request_rejected",
  "operation": "profile.update",
  "reasonCode": "JSON_DEPTH_LIMIT",
  "policyVersion": "profile-json-v3",
  "measuredBytes": 32769,
  "limitBytes": 32768,
  "decision": "reject",
  "contentIncluded": false
}
~~~

Values là **minh họa**. Metric labels dùng fixed enums như `operation`/`reasonCode`, không full URL/user fields.

### 33.3. Metrics nên đo

- Rejection rate/second theo route, actor cohort, policy version.
- Wire/decoded byte distributions của valid requests.
- Parser rejection cause: depth, syntax, tokens, duplicate, body.
- CPU/heap allocation/GC và p95/p99 parse latency.
- Queue backlog/worker saturation/DB query latency/failed jobs.
- Compatibility regressions của clients sau rollout.

### 33.4. Zero events không đồng nghĩa an toàn

Không có rejection có thể do traffic giảm hoặc collector lỗi. Kiểm **health, coverage và sampling** trước khi kết luận limits đang hoạt động.

### 33.5. Log amplification và log XSS

Một invalid body dài có thể sinh stack/raw body log còn lớn hơn chính body. Không ghi raw JSON mặc định, chỉ stable code, bounded counts và request ID, với RBAC/retention. Nếu dashboard dùng `innerHTML` để hiển thị payload trong log, giám sát tự tạo **stored XSS sink**; hiển thị như text.

## 34. Case study: body nén nhỏ vượt budget sau giải nén

### 34.1. Bối cảnh

Gateway chỉ nhìn `Content-Length` của compressed request, trong khi backend có middleware tự động inflate trước khi JSON parse:

~~~text
POST /api/preferences
Content-Encoding: gzip
wire: small
backend inflated body: above route budget
  -> JSON parser/object allocation
  -> validator finally rejects
~~~

### 34.2. Vì sao đây là defect?

Input bị reject **sau khi** decoder/parser đã tiêu tốn tài nguyên ngoài policy. Lặp nhiều requests có thể gây CPU/RAM pressure dù final status là 422.

### 34.3. Cách sửa

Nếu không cần request compression, **từ chối Content-Encoding ngoài identity** và test 415. Nếu cần, áp **compressed bytes + streaming inflated bytes + time budget**, rồi JSON parser depth/token constraints và schema.

### 34.4. Oracle đúng

Trong test sandbox, gửi fixture nén có size nằm trong wire cap nhưng inflated bytes vượt budget; xác minh decoder **dừng trước khi tạo full inflated buffer**, không DB side effects, không raw body logging, request/worker cleanup đúng. Đo peak memory/latency, không chỉ status.

### 34.5. Đánh giá tương thích

Một partner hợp lệ có thể đang gửi gzip. Không đổi global policy mù quáng; tạo route/partner exception được bảo vệ và đo impact. Quan trọng là **không để exception mở toàn bộ ứng dụng**.

## 35. Case study: JSON sâu và array rộng đánh bại một giới hạn đơn lẻ

### 35.1. Bối cảnh

Ứng dụng có `maxDepth=64` nhưng không giới hạn array length/total nodes. Một request body đúng JSON chứa array nhiều items; mỗi item dẫn đến DB write.

~~~text
"JSON depth is below 64"
  -> accept giant array
  -> allocate many DTOs
  -> loop over items
  -> DB writes / events flood
~~~

Parser làm đúng theo cấu hình; thiếu **schema maxItems** và **business batch quota** mới là ranh giới chưa được bảo vệ.

### 35.2. Giải pháp nhiều tầng

- Byte cap trước parser và token/depth limits khi parser hỗ trợ.
- Schema yêu cầu `items` ≤ allowed max, per-item types/ranges.
- Per-item authorization và tổng cost budget.
- Transaction/idempotency/partial failure semantics rõ.
- Rate/concurrency quotas cho actor và DB.
- Output size budget và logging đã giảm thiểu.

### 35.3. Test cả deep lẫn wide

Sinh **hai fixtures độc lập**: JSON sâu nhưng ít nodes, JSON nông nhưng nhiều items. Test trên runtime thật, xác nhận reject an toàn **trước DB writes**. Đừng coi pass ở depth test là bằng chứng width được bảo vệ.

### 35.4. Worker async làm thay đổi oracle

Một API có thể trả `202 Accepted` rồi mới xử lý batch. Test cần chờ job hoàn tất trong thời hạn, kiểm queue/side effects, không đánh PASS ngay vì HTTP request đã trả response thành công.

## 36. Case study: duplicate keys và sai khác gateway/backend

### 36.1. Bối cảnh

Gateway kiểm JSON request nhưng backend parse cùng raw bytes bằng parser/config khác:

~~~json
{
  "role": "viewer",
  "role": "admin"
}
~~~

Nếu một tầng kiểm `viewer` nhưng tầng thực thi dùng `admin`, trust boundary có thể bị phá. **Đây là kịch bản kiểm thử**, không khẳng định một runtime cụ thể chắc chắn thực thi theo hướng đó.

### 36.2. Phát hiện

Dùng exact raw JSON bytes trong staging, **không serialize từ map** vì duplicate members sẽ biến mất. So **parser A output, parser B output, schema validation, actor permissions và side effects**.

### 36.3. Sửa

Reject duplicate fields ở **ingress/parser tokenization** cho security-sensitive routes và bảo đảm downstream không parse lại bytes theo chính sách khác; dùng **typed DTO + server-owned authorization context**. Chặn duplicates không thay object-level authorization.

### 36.4. Test oracle

Expected là safe rejection trước DB, stable reason code và không có privilege changes. Nếu một API thật sự cho duplicates, phải chứng minh **tất cả layers thống nhất một representation và không có quyền nào được quyết định từ raw body**.

## 37. Triển khai JSON parser limits từng bước

### Bước 1 — Inventory mọi JSON parse path

Tìm HTTP controllers, GraphQL endpoints, API gateway conversions, queue consumers, webhook signature verifiers, WebSocket messages, logs và các field JSON string lồng trong form/query. Đừng chỉ tìm `JSON.parse`; framework binders có thể parse trước handler.

### Bước 2 — Thu thập baseline hợp lệ

Đo body wire/decoded bytes, nesting depth, array/item counts, field lengths, parse latency và memory trên **dữ liệu có chính sách privacy**. Không log raw bodies của khách chỉ để tính percentile.

### Bước 3 — Phân loại endpoint theo workflow

Tách profile/search, bulk import, GraphQL, webhook, telemetry và file upload. Chọn per-route budgets có owner; đặt **global ceiling** bảo vệ hệ thống và exceptions có bằng chứng.

### Bước 4 — Cấu hình ingress trước body parser

Giới hạn bytes thực, slow-client timeouts, concurrency/rate. Xác định bên nào xử lý gzip/br, làm sao đo inflated bytes và khi nào reject. Test actual proxy/server path.

### Bước 5 — Áp parser-level constraints

Khi parser hỗ trợ, đặt max nesting/token/number length và duplicate field policy trước parse. Không bỏ qua exception cấu hình “unsupported” rồi chạy parser mặc định **nếu constraint đó bắt buộc cho trust boundary**.

### Bước 6 — Typed DTO và schema

Đặt `additionalProperties:false` hoặc tương đương theo từng nested object, strict types, strings, enum, arrays, numeric range và child-depth limits. Không dùng raw request body sau validation để ghi ORM/DB.

### Bước 7 — Giới hạn downstream operations

Thêm query predicate count, max rows, batch quotas, per-actor authorization, worker deadlines, DB timeout, idempotency và response size limits. Một JSON body nhỏ vẫn có thể tạo work lớn.

### Bước 8 — Tạo positive và negative corpus

Kiểm valid boundary, syntactic rejects, duplicate/raw bytes, deep/wide, large token, gzip expansion, GraphQL complexity và nested patch permissions. Dùng test tenants/fixtures và network isolation.

### Bước 9 — Canary/rollout có đo compatibility

Theo dõi 413/400/422, latency, heap/GC, rejection theo policy version và legitimate clients bị ảnh hưởng. Không tắt global limits để chữa một compatibility issue; tạo **exception có giới hạn/owner** nếu thực sự cần.

### Bước 10 — Duy trì theo phiên bản

Khi nâng framework/parser/serializer, API schema hoặc thêm endpoint mới, chạy lại regression tests và kiểm **effective instance**. Một JSON parser được cấu hình an toàn trong utility không chứng minh framework converter, queue consumer và logger dùng cùng chính sách.

### 37.1. Bảng quyết định cho operations team

| Tình huống | Hướng xử lý |
| --- | --- |
| Valid requests bị 413 nhiều sau release | Xác minh route/size histogram/encoding; điều chỉnh có phạm vi, không bỏ cap toàn hệ thống. |
| Gzip inflates quá nhiều | Reject compressed bodies hoặc bounded inflater. |
| Parser depth errors bất thường | Kiểm feature mới, nested content source và capacity; không tăng lên vô hạn. |
| 500 do parser exception | Map safe errors, thêm tests, kiểm cấu hình và resource exhaustion. |
| 200 nhưng query rất đắt | Sửa query-cost/business limits; parser size không phải root cause. |
| Legitimate bulk job cần size lớn | Dedicated endpoint/job, async chunks/NDJSON, per-operation quotas. |
| Không thấy rejection metrics | Kiểm instrumentation/traffic/collector health trước khi kết luận. |

## 38. Các ngộ nhận phổ biến về JSON parser limits

**“Đặt `Content-Length` tối đa 32 KiB là đủ.”** Không. Header không thay việc đếm bytes thực; gzip hoặc middleware có thể tạo representation sau decode lớn hơn nhiều.

**“Giới hạn body bytes bảo đảm không hết RAM.”** Không tuyệt đối. Parser/DTO tạo object graph, copies và logs; peak memory có thể lớn hơn nhiều wire bytes.

**“Chỉ cần `maxDepth` để chống JSON DoS.”** Không. Array/object nông nhưng rộng, string cực dài hoặc nhiều requests nhỏ vẫn có thể gây tải lớn.

**“Post-parse validation bảo vệ giai đoạn parser.”** Không. Depth/node checks sau `JSON.parse` chỉ chạy khi parser đã tiêu tốn công tạo tree. Cần ingress/tokenizer limits.

**“Parser streaming nghĩa là toàn hệ thống không buffer.”** Không. Serializer/DTO mapper hoặc handler có thể build full tree/list; phải review actual data flow.

**“Body lớn luôn nguy hiểm, body nhỏ luôn an toàn.”** Không. Query filter phức tạp, batch actions hoặc GraphQL query có thể rất nhỏ nhưng tạo nhiều DB/worker operations.

**“JSON là data format, không thể injection.”** Không. Nested object có thể bị dùng làm NoSQL operators, string thành SQL identifier, URL, template source hoặc HTML sink.

**“Parser đã parse JSON hợp lệ thì input đã được validate.”** Không. JSON grammar không kiểm role, tenant, query-cost, enum, null semantics hoặc unknown fields.

**“`strict:true` của Express tương đương strict JSON Schema.”** Không. Nó chỉ liên quan root parsing behavior của middleware; không bảo vệ nested types, size từng field hoặc authz.

**“`express.json({limit})` áp lên WebSocket và multipart.”** Không. WebSocket messages và multipart file/field parsing là những pipelines riêng.

**“Bật `inflate:true` và đặt wire-size limit là đủ.”** Không. Cần biết library đo limit ở representation nào, có hard inflated-size cap hay không và đo actual pipeline.

**“`MAX_CONTENT_LENGTH` của Flask tự giới hạn JSON nesting.”** Không. Nó giới hạn request content size, không phải cây JSON hoặc query AST.

**“Pydantic validation đã bảo vệ parser trước khi body được đọc.”** Không. Với auto-bind route, framework thường parse JSON trước model validation; cần ingress/stream budget.

**“JSON trong Python luôn nghiêm ngặt với NaN/Infinity.”** Không. `json.loads` có behaviors/extensions cần kiểm; có thể dùng `parse_constant` để reject.

**“Jackson `maxStringLength` đồng nghĩa tổng JSON size.”** Không. Nó là giới hạn token thuộc class tương ứng, không thay raw/inflated document bytes cap.

**“Một ObjectMapper hardened áp cho mọi Spring API.”** Không nếu converters/clients/jobs dùng instances khác; phải xác minh effective ObjectMapper/JsonFactory.

**“ASP.NET Core có `MaxDepth` thì mọi `Dictionary` đều được validate schema.”** Không. MaxDepth là parser setting; DTO/unknown fields và business rules là tầng khác.

**“Go `DisallowUnknownFields` tự chặn duplicate keys.”** Không. Nó được dùng để reject unknown struct fields trong context phù hợp; duplicate behavior phải kiểm riêng.

**“`json_decode(depth)` của PHP giới hạn số array items.”** Không. Nó nhắm nesting depth theo parser semantics, không phải width/items/bytes.

**“Một HTTP 413 chứng minh không có tài nguyên nào bị dùng.”** Không. Có thể body đã được buffer/decompress trước khi limit được kiểm; cần đo stage và memory/CPU.

**“Một HTTP 422 chứng minh không có side effect.”** Không. Validate quá muộn có thể sau DB write/queue event; test trạng thái trước/sau.

**“Status 200 nghĩa là input đã hợp lệ.”** Không. Một request ngoài contract có thể làm query rộng hơn hoặc mutate privileged field nhưng vẫn trả 200.

**“Chỉ cần reject `__proto__` là hết prototype pollution.”** Không. Rủi ro phụ thuộc deep merge/mapping, reserved keys và object model; dùng typed DTO và approved properties.

**“Chỉ blacklist `$ne` là ngăn NoSQL injection.”** Không. Tránh đưa raw object vào query grammar; server phải build filter từ enum/typed fields.

**“`Content-Type:application/json` chứng minh bytes là JSON hợp lệ.”** Không. Media type chỉ là client claim; parser và schema phải kiểm.

**“GraphQL query depth trùng JSON nesting depth.”** Không. GraphQL query AST và JSON envelope/variables là hai parsers/limits khác nhau.

**“Nếu request JSON bị giới hạn thì response chắc chắn nhỏ.”** Không. Input ngắn có thể trả rất nhiều rows hoặc tạo huge entity graph.

**“JSON từ DB/queue đã trusted.”** Không. Nó có thể bắt nguồn từ một upload/partner trước đó và được parse lại ở worker nhiều quyền.

**“Không có 500 trong fuzz tests nghĩa là an toàn.”** Không. Phải kiểm 4xx đúng lúc, positive behavior, authz, query AST và side effects.

**“Cứ tăng limits nếu khách gặp lỗi.”** Không. Cần đo legitimate workload, phân biệt route và mở có owner/monitoring/quotas, tránh tắt global protection.

**“Dùng raw JSON body làm metrics label sẽ giúp điều tra tốt hơn.”** Không. Nó có thể chứa PII/secrets, tạo cardinality cao, log amplification và stored XSS ở dashboard.

**“Một parser limit policy có thể dùng mọi phiên bản thư viện mà không test.”** Không. Defaults, tính năng và semantics có thể đổi; phải gắn config với deployed version và regression suite.

**“Timeout của HTTP bảo đảm DB/parser đã dừng.”** Không. Cần cancellation thật, worker deadlines và cleanup; client disconnect có thể không dừng background job.

## 39. Checklist trước khi merge và triển khai

1. **Ownership:** API/route có owner, policy version và target deployment rõ?
2. **Sources:** Đã liệt kê HTTP, GraphQL, multipart, WebSocket, queues, logs, JSON-in-string?
3. **Contract:** Root JSON type, required fields và media type được ghi rõ?
4. **Content-Encoding:** Có chặn hoặc hỗ trợ gzip/br theo policy có giới hạn?
5. **Wire bytes:** Edge/server có giới hạn bytes thực, không chỉ dựa header?
6. **Inflated bytes:** Giải nén có hard output cap trước full allocation?
7. **Slow clients:** Có body read/deadline và request concurrency limits?
8. **Parser instance:** Xác định đúng parser/converter đang parse runtime?
9. **Parser version:** Biết version/dependency options, defaults và behavior?
10. **Parser depth:** Max depth được cấu hình khi parser hỗ trợ?
11. **Token limits:** Max string/number/name tokens được áp nếu có?
12. **Total nodes:** Có node/field count budget ở lớp phù hợp?
13. **Array width:** `maxItems` và per-route batch limits rõ?
14. **Object width:** `maxProperties`/unknown-key policy cho nested objects?
15. **Key length:** Property-name length/grammar bounded?
16. **String length:** Field-specific lengths và total encoded size bounded?
17. **Unicode:** UTF-8/invalid sequences và normalization stage rõ?
18. **Numbers:** Integer strictness, precision/scale, ranges và exponent handling?
19. **Nonstandard syntax:** Comments/trailing commas/NaN/Infinity theo contract?
20. **Duplicate keys:** Parser ingress reject nếu policy yêu cầu?
21. **Casing:** Field aliases/case-insensitive binding không bypass DTO?
22. **Trailing content:** Single JSON document endpoint reject extra values?
23. **Parse-once:** Không có double parse âm thầm với parser/config khác?
24. **DTO:** Dùng typed schema và dựng command từ approved fields?
25. **Unknown fields:** Reject/ignore policy có kiểm ở tất cả nested nodes?
26. **Strict types:** Không coercion boolean/string/float thành privileged integer?
27. **Missing/null:** Defaults không tạo query unlimited hoặc bỏ permissions?
28. **Authentication:** Actor identity không lấy từ raw JSON?
29. **Authorization:** Role/tenant/resource scope được check độc lập schema?
30. **Mass assignment:** Không deep-merge raw JSON vào entity/config?
31. **Prototype pollution:** Reserved keys và actual merge paths được test?
32. **JSON Patch:** Canonical paths/operations có authz và atomicity?
33. **NoSQL:** User không quyết định raw operator/query AST?
34. **SQL:** Values bound, identifiers/directions server allowlist?
35. **GraphQL:** Separate query depth/complexity/batch budgets?
36. **DB budgets:** Max rows, query time, predicate/joins/scan cost?
37. **Jobs:** Per-request/actor side effects, concurrency và retries bounded?
38. **Response:** Serialization depth/size và pagination/quota phù hợp?
39. **Output encoding:** JSON-to-HTML/script/URL được xử lý đúng ngữ cảnh?
40. **Error mapping:** 400/413/415/422/429 đúng public API contract?
41. **No disclosure:** Errors/logs không raw input, secrets hoặc stack?
42. **Observability:** Reason code/policy version, bytes, depths, rates được đo?
43. **Metrics privacy:** Không dùng full URL/user input làm labels?
44. **Health:** Collector/gateway limits có monitoring và alert khi hỏng?
45. **Unit tests:** Strict parser/shape/schema và numeric boundary được test?
46. **Integration tests:** Actual ingress/middleware/converter được gọi?
47. **Decompression tests:** Wire vs inflated limits được xác minh trong lab?
48. **Parser differential:** Gateway/backend cùng hiểu security fields?
49. **Side-effect oracle:** Rejected requests không DB write/job/network effects?
50. **Positive corpus:** JSON hợp lệ ở gần ngưỡng vẫn được chấp nhận?
51. **Resource tests:** CPU/heap/GC/timeout behavior được đo trong budget?
52. **Failure cleanup:** Client abort/parser error không để worker treo?
53. **Rollout:** Canary, compatibility, rollback và exception policy?
54. **Dependency upgrade:** Parser/framework changes có regression suite?
55. **Documentation:** Có bảng giới hạn, đơn vị và semantics theo route?
56. **Defense in depth:** Limits không bị xem là thay authorization và injection-safe APIs?

### 39.1. Checklist cần gắn với bằng chứng

Trong pull request, với các trường rủi ro cao ghi **route/path, giới hạn và đơn vị, parser/config instance, test name, policy version và trạng thái**. Nếu không có bằng chứng thực nghiệm cho compressed request, không tick “Inflated bytes: PASS” chỉ vì gateway đặt `maxBodySize`.

### 39.2. Mẫu mini-review comment

~~~text
Concern: Profile JSON route has 32 KiB request cap, but no
  verified depth/duplicate-key policy at the actual mapper.
Evidence: HTTP body middleware config exists; DTO parser
  provider/version and secondary JSON.parse paths not checked.
Action: Verify effective converter, add strict DTO and
  bounded syntax/duplicate/depth tests at actual ingress.
Status: NEEDS_VERIFICATION, not "exploited".
~~~

Comment nêu một giả định cần kiểm; không gán mức độ sự cố hay exploit khi chưa có bằng chứng về behavior/impact.

## 40. Câu hỏi tự đánh giá

**Câu 1.** Vì sao giới hạn JSON body 32 KiB không tự bảo vệ RAM khỏi mọi trường hợp?

**Trả lời:** Parser và framework có thể giữ nhiều bản sao, decoded string, object graph, DTO và logs; compressed body có thể inflate lớn hơn. Cần nhiều budgets và đo memory theo concurrency.

**Câu 2.** Giới hạn depth và array length khác nhau như thế nào?

**Trả lời:** Depth giới hạn mức lồng object/array, còn array length giới hạn số children ở một cấp. JSON nông và rộng vẫn có thể tiêu tốn nhiều tài nguyên.

**Câu 3.** Vì sao post-parse tree walker không thay parser-level depth guard?

**Trả lời:** Khi walker chạy, parser đã tạo tree và tiêu CPU/RAM. Parser-level limits có thể dừng sớm hơn trước khi allocation sâu hoặc token quá lớn.

**Câu 4.** `Content-Length` có đủ tin cậy làm giới hạn duy nhất không?

**Trả lời:** Không. Header có thể vắng hoặc transport behavior khác; cần đếm bytes thực đọc và đặt limits theo representation thực.

**Câu 5.** Khi hỗ trợ gzip request, phải kiểm những budgets nào?

**Trả lời:** Compressed wire bytes, decompressed bytes trước full buffer, CPU/time, JSON parser tokens/depth và schema/business work. Không chỉ dựa expansion ratio.

**Câu 6.** Express `strict:true` có chặn unknown nested fields không?

**Trả lời:** Không. Nó điều khiển root parsing behavior theo middleware; unknown fields phải được DTO/schema validator kiểm và không được copy raw body vào entity.

**Câu 7.** Flask `MAX_CONTENT_LENGTH` giải quyết những gì?

**Trả lời:** Hạn chế request content size qua Flask/Werkzeug request APIs; không đặt max JSON depth, array count, numeric ranges hoặc query cost.

**Câu 8.** FastAPI Pydantic model có bảo vệ parser trước khi đọc body không?

**Trả lời:** Với auto-bind, framework thường parse body trước model validation. Muốn early byte cap cần proxy/ASGI middleware/stream handler phù hợp.

**Câu 9.** Jackson `StreamReadConstraints` dùng khi nào?

**Trả lời:** Trên các phiên bản hỗ trợ, nó đặt giới hạn tokenizer như depth/string/number token length. Phải gắn vào `JsonFactory` thực sự được `ObjectMapper`/HTTP converter dùng.

**Câu 10.** `MaxDepth` của System.Text.Json có thay object property-count limit không?

**Trả lời:** Không. Depth không giới hạn số siblings hoặc business batch operations; cần DTO/schema/array/node quotas.

**Câu 11.** Tại sao Go handler phải decode lần hai rồi kỳ vọng `io.EOF`?

**Trả lời:** Để bảo đảm request chứa đúng một JSON document, không có value thứ hai hoặc trailing non-whitespace garbage. Đường đọc cũng giúp thực thi total body byte cap.

**Câu 12.** PHP `json_decode($raw, true, ...)` có điểm cần chú ý với empty arrays/objects?

**Trả lời:** Khi assoc=true, cả JSON object và array thành PHP arrays; nếu cần phân biệt root `{}` và `[]`, dùng stdClass mode hoặc parser/schema phù hợp.

**Câu 13.** Vì sao duplicate keys có thể nguy hiểm?

**Trả lời:** Gateway/backend hoặc validator/mapper có thể chọn giá trị khác nhau. Một tầng kiểm một permission field nhưng tầng sau thực thi giá trị khác tạo parser differential và có thể vượt trust boundary.

**Câu 14.** `JSON.parse` tự gây prototype pollution không?

**Trả lời:** Không phải kết luận chung. Rủi ro thường ở bước tiêu thụ/deep merge/assignment object keys; cần typed DTO và kiểm actual mapping path.

**Câu 15.** Vì sao body nhỏ không có nghĩa DB request rẻ?

**Trả lời:** Một nested filter, GraphQL query hoặc batch operation ngắn có thể sinh nhiều DB scans/resolver calls. Cần query/operation cost budgets riêng.

**Câu 16.** HTTP 422 có chứng minh không có thay đổi trái phép không?

**Trả lời:** Không. Nếu validation diễn ra sau DB/queue side effects, lỗi vẫn có thể xảy ra. Integration tests phải kiểm state/side effects.

**Câu 17.** Vì sao GraphQL cần limits ngoài JSON parser?

**Trả lời:** JSON envelope/variables là một parser, nhưng GraphQL query string có AST/selection/resolver complexity riêng. JSON depth thấp không ngăn GraphQL query tốn kém.

**Câu 18.** Nếu một import hợp lệ cần body lớn hơn global cap nên làm gì?

**Trả lời:** Dùng route/job profile riêng với authorization, bounded decoding, batch/node/query limits, async processing, monitoring và owner; không tắt cap cho mọi endpoint.

**Câu 19.** Trong logs của parser errors, nên giữ gì?

**Trả lời:** Request ID, operation/route template, reason/policy version, bounded counts và status. Không mặc định log full malformed JSON, stack, secrets hoặc user PII.

**Câu 20.** Vì sao cần test trên HTTP stack thật?

**Trả lời:** Unit test một parser helper không chứng minh proxy, framework middleware hoặc model binder thực sự dùng helper và limit. Test actual ingress sẽ kiểm hiệu lực ở đúng thời điểm.

## 41. Ghi nhớ

**JSON parser limits** không chỉ là một con số tối đa cho HTTP body. Một chính sách đủ mạnh phải bao phủ **bytes trên dây và sau giải nén, độ sâu, token lengths, keys/arrays/nodes, numeric semantics, duplicate members, parser timing và downstream work**. Limit nào chỉ chạy sau parse phải được hiểu đúng điểm mù của nó; limit nào nằm ở framework phải được kiểm **effective parser instance và middleware order**.

**Quy trình triển khai:** xác định API contract và dữ liệu hợp lệ → đặt ingress/decompression cap trước parser → dùng parser-level depth/token constraints khi hỗ trợ → validate strict typed DTO theo nested fields → authorize actor/resource → xây query/operation bằng server-owned grammar → giới hạn DB, worker, response và log → test bằng synthetic boundary fixtures và side-effect oracles → rollout có quan sát compatibility và kiểm lại khi nâng framework.

Đây là sự vận dụng nguyên tắc của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **dữ liệu ít tin cậy không được tự quyết định cú pháp, quyền hoặc khối lượng công việc vô hạn của interpreter**. Parser limits cung cấp **hàng rào tài nguyên**, còn **parameterization, strict schema, authorization và output encoding theo ngữ cảnh** bảo vệ ranh giới injection; cả hai nhóm biện pháp phải được kiểm chứng trên luồng xử lý thực tế.
