# Protocol fuzzing: kiểm thử biến thể giao thức để phát hiện sai lệch parser và nguy cơ injection

> **Chương:** Fuzzing  
> **Bài học:** Protocol fuzzing  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành truy vấn, lệnh hoặc cú pháp thực thi; bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **protocol fuzzing** và phân biệt với fuzzing một hàm xử lý chuỗi, fuzzing API nghiệp vụ hoặc kiểm thử tải.
2. Xây **mô hình giao thức** gồm transport framing, grammar, encoding, state machine, authentication và ranh giới giữa các tầng.
3. Tạo corpus hợp lệ, gần hợp lệ và cố ý sai dạng với **size/depth/time bounds** rõ.
4. Chọn mutation-based, generation-based, grammar-aware, stateful, coverage-guided và differential fuzzing phù hợp.
5. Viết **test oracle** cho parse consistency, fail closed, không truy cập sai tenant, không lộ dữ liệu, không có side effects trái phép.
6. Tìm parser differentials giữa gateway, proxy, framework, service và downstream interpreter mà không cần dựng một cuộc tấn công thật.
7. Kiểm tra các biên HTTP/1.1–HTTP/2–HTTP/3, URL/form encoding, JSON, XML, multipart, WebSocket, gRPC/Protobuf và GraphQL ở mức phòng vệ.
8. Hiểu cách một thông điệp giao thức hợp lệ có thể chứa **giá trị** nguy hiểm nếu service lại đưa value đó vào SQL, shell, LDAP, XPath, template hoặc HTML.
9. Tạo harness Python/Hypothesis, Go fuzz tests và các assertion integration trong môi trường được cấp quyền.
10. Thiết lập seed management, sanitizers, crash triage, minimization, coverage, CI, telemetry và tiêu chí dừng an toàn.

## 1. Protocol fuzzing là gì?

**Protocol fuzzing** là kỹ thuật tự động tạo hoặc biến đổi thông điệp, luồng thông điệp hay trạng thái trao đổi của một giao thức nhằm quan sát hệ thống xử lý các trường hợp bình thường, sai dạng và ở ranh giới. Giao thức có thể là:

- HTTP request/response, bao gồm path, query, headers, body và cách định khung.
- JSON/XML trong REST, SOAP và webhook.
- WebSocket handshake và data frames.
- gRPC/Protocol Buffers.
- Một binary application protocol có header, độ dài, checksum và payload.
- Một giao thức trạng thái gồm `HELLO → AUTH → ACTION → CLOSE`.
- Protocol giữa API gateway, service, queue consumer và data store.

Mục tiêu không phải chỉ tìm crash. Test có thể phát hiện:

- Parser chấp nhận dữ liệu trái contract.
- Validator và consumer **diễn giải hai biểu diễn khác nhau**.
- App trả response không hợp lệ.
- Resource use tăng bất thường.
- Một lỗi làm hệ thống fallback sang xử lý kém an toàn.
- Authorization bị bỏ qua sau khi decoder/state machine lệch.
- Request có dữ liệu nhập liệu bị đưa vào một ngôn ngữ truy vấn/thực thi ngoài ý muốn.

**Protocol fuzzing là một kỹ thuật phát hiện điểm yếu**, không thay các biện pháp phòng ngừa injection ở sink.

## 2. Tại sao protocol fuzzing liên quan Injection Prevention?

Một dịch vụ có thể có luồng:

```text
Bytes từ mạng
    |
    v
Transport/parser -> JSON/XML/query/headers
    |
    v
Schema validator + normalization
    |
    v
Business authorization
    |
    v
SQL/NoSQL/LDAP/XPath/CLI/template/HTML sink
```

Nếu một parser giữ ký tự ở dạng escaped, nhưng thành phần tiếp theo decode thêm và coi nó là delimiter hoặc syntax, validation có thể được thực hiện trên **một biểu diễn khác** với biểu diễn cuối cùng đến sink.

Ví dụ:

- Gateway nhận path một segment, router sau đó hiểu thành nhiều segments.
- JSON validator coi field là string, nhưng service truyền raw object vào NoSQL query.
- Multipart parser hiểu filename khác với storage adapter.
- WebSocket reconnect cho phép state xử lý message khác trước khi auth hoàn tất.
- Một XML document bị parse cùng policy khác nhau tại ingest và worker.
- Query text được serialize an toàn thành JSON nhưng sau đó dùng trong `innerHTML`.

**Fuzz giúp lộ chênh lệch và đường lỗi**, còn thiết kế an toàn cần strict parsing, typed schema, data/code separation, authorization và output encoding.

## 3. Protocol là hợp đồng, không chỉ tập byte

Để fuzz có giá trị, trước hết ghi rõ:

| Thành phần | Ví dụ | Điều cần kiểm tra |
|---|---|---|
| Transport | TCP, TLS, HTTP/2 stream | Framing, ordering, timeout |
| Grammar | Request line, header, JSON object | Valid/invalid syntax |
| Encoding | UTF-8, percent, Base64, gzip | One authoritative decode |
| Message schema | `userId`, `filter`, `action` | Types, unknown fields, limits |
| State machine | Unauthenticated → authenticated | Legal transitions |
| Identity | Token, certificate, session | Verification, expiry, binding |
| Authorization | Principal × action × resource | Deny unless Permit |
| Consumer | SQL, XML/XPath, CLI, template | Values stay data |
| Response | HTTP status, JSON, frames | Complete, redacted, bounded |
| Observability | Trace/event IDs | Safe logs, bounded labels |

Một byte sequence có thể đúng cú pháp nhưng sai state. Một message có thể hợp lệ về state nhưng sai quyền. Một message có thể không làm crash mà vẫn gây **cross-tenant read**.

Do đó, oracle phải kiểm cả **nghĩa và hậu quả**.

## 4. Phân biệt các hình thức fuzzing

| Phương pháp | Cách sinh test | Ưu điểm | Giới hạn |
|---|---|---|---|
| Mutation-based | Thay bit/byte/field của seed | Dễ bắt đầu, khám phá lỗi parser | Nhiều mẫu vô nghĩa |
| Generation-based | Sinh theo grammar/schema | Chạm được nhánh xử lý sâu | Grammar có thể thiếu |
| Grammar-aware mutation | Biến đổi có giữ cấu trúc cần thiết | Hữu ích với JSON/HTTP/Protobuf | Cần mô hình đúng |
| Stateful/model-based | Sinh chuỗi message hợp lệ/sai state | Bắt lỗi auth, reconnect, retry | Harness phức tạp |
| Coverage-guided | Tối ưu inputs mở nhánh mới | Tìm crashes/edge paths | Coverage không đo hết security |
| Differential | Cho cùng input qua hai parsers | Tìm parser disagreement | Khác output đôi khi hợp lệ |
| Metamorphic | Biến đổi input theo quan hệ dự kiến | Kiểm invariants khi không có output oracle đầy đủ | Phải định nghĩa relation đúng |
| Property-based | Sinh dữ liệu để kiểm invariant | Regression dễ bảo trì | Không thay fuzz network stack |

Trong thực tế có thể kết hợp: grammar-aware generator sinh HTTP requests hợp lệ, rồi stateful driver thực thi nhiều bước, coverage-guided search giúp tìm parser states hiếm và differential test so edge/router interpretations.

## 5. Một threat model cụ thể

Giả sử API:

```text
POST /api/documents/search
Content-Type: application/json

{"tenant":"A","query":"report","sort":"created_newest"}
```

Các nguồn ít tin cậy:

- HTTP wire encoding/framing.
- Header/query parameters.
- JSON body, kể cả nested objects.
- Client-selected `sort`.
- Token/session nếu chưa verify.
- Webhook/queue message được replay.

Các controls cần test:

1. Header/body size cap.
2. One parser contract cho HTTP + JSON.
3. Strict JSON schema; `query` là string, `sort` thuộc enum.
4. `tenant` phải đến từ principal đã xác thực, **không tin body**.
5. SQL values được bind; dynamic `ORDER BY` là server-owned allowlist.
6. Query result scope theo tenant.
7. Output JSON serializer, không raw HTML.
8. Fail closed khi parser, authz, query builder lỗi.
9. Bounded retries/requests.
10. Structured errors, không raw SQL hoặc stack trace.

Một testcase chỉ cần sai một phần cấu trúc để phát hiện vấn đề; không cần dùng dữ liệu của khách hàng.

## 6. Kiến trúc harness kiểm thử

```mermaid
flowchart TD
  A[Seed corpus + protocol model] --> B[Generator / mutator]
  B --> C[Bounded sender hoặc direct parser call]
  C --> D[Sandbox target: parser + service]
  D --> E[Response/status/frames]
  D --> F[Security event/DB query counter]
  D --> G[Resource metrics]
  E --> H[Oracles]
  F --> H
  G --> H
  H --> I{Invariant violated?}
  I -- No --> J[Keep coverage or next sample]
  I -- Yes --> K[Minimize + redact + reproduce]
  K --> L[Regression test / fix]
```

Cần phân biệt **trình tạo dữ liệu** và **thiết bị đo hậu quả**. Một HTTP 403 có thể đến sau khi handler đã enqueue job. Vì vậy chỉ assert status không đủ; phải kiểm DB/queue/file/tool side effects.

Test target được triển khai trên local loopback hoặc môi trường staging cô lập, dùng dữ liệu giả, không có credentials production.

## 7. Trước khi fuzz: phạm vi và quyền

Một quy tắc không thể bỏ qua: chỉ chạy protocol fuzzing trên **mục tiêu bạn sở hữu hoặc được phép kiểm thử**.

Cấu hình an toàn:

- Prefer direct parser tests hoặc in-memory service.
- Sandbox/container/VM với dummy DB.
- Egress mặc định chặn, đặc biệt cloud metadata/internal network.
- Không thực hiện giao dịch thật hay gửi email/SMS đến người thật.
- Dữ liệu test không chứa PII/secrets production.
- Giới hạn số mẫu, request rate, concurrency, file size và thời gian.
- Tắt tự động follow redirects ra khỏi scope.
- Theo dõi CPU/RAM/disk và dừng khi chạm budget.
- Test TLS/cert chính sách riêng; không tắt verification trong code production để fuzz dễ hơn.
- Có cleanup/reseed state và audit riêng.

**Protocol fuzzing trên một endpoint public không được tự động coi là được cấp quyền chỉ vì endpoint truy cập được qua Internet.**

## 8. Tìm parser đầu tiên và parser cuối cùng

Một request qua nhiều tầng:

```text
Client
   → CDN/WAF
   → load balancer/reverse proxy
   → application router
   → body parser
   → schema validator
   → database/CLI/template
```

Hãy ghi lại:

- Tầng nào xử lý percent decoding?
- Tầng nào normalize path, Unicode, IDNA?
- Ai quyết định duplicate headers/query parameters?
- Ai xử lý content compression, chunking và body limits?
- Parser nào phân biệt JSON number/string/null?
- Liệu worker lại decode dữ liệu đã parse?
- Output encoder chạy ở đâu?

**Điểm cần chú ý là “validate giá trị A, use giá trị B”**. Một fuzz case có thể được edge chấp nhận nhưng app từ chối là hành vi hoàn toàn đúng nếu contract quy định như vậy; test oracle phải xác định kỳ vọng theo từng tầng.

## 9. Xác định mức độ bảo toàn tính hợp lệ

Chia corpus thành bốn nhóm:

1. **Valid:** đúng wire grammar, đúng schema và được phép theo policy.
2. **Syntactically valid but semantically invalid:** JSON hợp lệ nhưng `sort` không thuộc enum, resource sai tenant.
3. **Near-valid:** thiếu delimiter, length field sai, UTF-8 invalid, header duplicate.
4. **Malformed/adversarial:** cấu trúc không thể parse hoặc vượt budget.

Tỷ lệ mẫu phải phù hợp mục tiêu:

- Fuzz parser robustness cần nhiều near-valid/malformed.
- Fuzz authorization cần đủ valid messages để vào sâu service.
- Fuzz downstream injection cần values có ký tự “trông giống cú pháp” **bên trong message hợp lệ**.
- Stateful fuzz cần chuỗi message hợp lệ để đi qua auth/handshake, sau đó thay sequence có kiểm soát.

Nếu 99% mẫu bị reject ngay ở byte đầu, coverage của phần business rất thấp.

## 10. Seed corpus có kiểm soát

Một seed corpus tốt nên có:

- Request tối thiểu hợp lệ.
- Request đầy đủ fields tùy chọn.
- UTF-8 tiếng Việt/emoji hợp lệ.
- Empty array/object/string theo schema.
- Multipart với đúng boundary.
- Một WebSocket handshake hợp lệ và một message JSON.
- Một Protobuf message hợp lệ.
- Một XML document không có DTD.
- Một chuỗi state gồm handshake/auth/action/close.
- Một response hợp lệ để test parser client.

Đừng sao chép request thực chứa cookie/session token vào corpus. Nếu cần mẫu production, phải **sanitize, giảm kích thước, loại secrets và xác minh không còn PII**.

Seed metadata nên có `format`, `version`, `expected_stage` và `authorization_context`; không cần lưu raw IP/user ID trong tên file testcase.

## 11. Seed evolution và corpus diversity

Fuzzer có thể giữ mẫu sinh nhánh mới hoặc phát hiện invariant mới. Tuy nhiên corpus lớn không tự đồng nghĩa coverage tốt.

Các yếu tố:

- Protocol version và supported features.
- Parser state transition.
- Message field types.
- Boundary lengths.
- Multiple encodings.
- Error branches.
- Auth vs unauthenticated states.
- Valid vs malformed ratio.
- Worker/resource budgets.
- Trường hợp đã từng gây bug.

Thường nên **deduplicate** theo coverage/fingerprint và giữ một **minimal regression corpus** trong repository riêng của suite (bài này không tạo file test mới). Mọi input giữ lại phải được rà soát secrets.

## 12. Mutation operators theo lớp

Đừng chỉ flip bytes ngẫu nhiên. Chọn operators theo grammar:

| Lớp | Mutation an toàn trong sandbox |
|---|---|
| Byte | Truncate, duplicate, replace vài byte |
| Charset | Invalid UTF-8, combining characters, BOM |
| Framing | Declared length lệch actual bytes |
| Header | Case variants, duplicate field, whitespace |
| Path/query | Percent escape, plus/space, duplicate key |
| JSON | Type change, nested array, unknown field |
| XML | Namespace, attribute, depth, malformed tags |
| Multipart | Boundary mismatch, filename metadata |
| State | AUTH thiếu, message out of order, retry |
| Response | Missing field, truncated JSON, unexpected status |
| Compression | Compressed/uncompressed size mismatch |
| Authorization | Resource ID khác tenant, expired token fixture |

Mỗi operator phải có **điều kiện dừng và phạm vi**. Không tạo “zip bomb” không giới hạn; dùng compressed fixture bé, đặt decoded-byte limit và test reject.

## 13. Boundary values có giá trị cao

Với trường giới hạn `max_bytes=4096`, nên thử:

```text
0, 1, 4095, 4096, 4097 bytes
```

Với số phần tử tối đa 100:

```text
0, 1, 99, 100, 101 items
```

Với integer typed field:

```text
minimum, minimum-1, maximum, maximum+1
```

Với Unicode:

- Một code point bằng nhiều bytes UTF-8.
- NFC/NFD equivalents nếu protocol/identity policy liên quan.
- Ký tự NUL/control trong string.
- U+2028/U+2029 trong JSON/JS embedding khi có HTML sink.
- Unpaired surrogates trong formats cho phép represent dưới escape nhưng downstream có thể không nhận.
- Byte order mark nếu format có hoặc không cho phép.

**Mỗi giới hạn phải có đơn vị**: bytes on wire, decoded bytes, code points, JSON depth, records, CPU time hoặc network frames.

## 14. Fuzzing không phải gửi càng nhiều bytes càng tốt

Resource exhaustion thường khiến fuzz chạy chậm mà không thêm tín hiệu.

Một budget ví dụ cho CI local:

- 300–2.000 generated cases tùy target.
- 4 KiB raw input mỗi case cho parser đơn giản.
- Độ sâu JSON tối đa 8.
- 100 records/frames tối đa mỗi testcase.
- 100–500 ms timeout mỗi iteration khi phù hợp target.
- Concurrency 1–4 workers và memory limit.
- Egress disabled.
- Tổng CI duration theo release requirements.

Các con số là **tham số minh họa**, không phải giới hạn chuẩn. Với parser phức tạp, limits cần đo trên fixture baseline. Quan trọng là test không cần dồn 10 GiB dữ liệu vào hệ thống để chứng minh input cap 1 MiB hoạt động.

## 15. Test oracle: crash không phải kết quả duy nhất

Có ít nhất sáu oracle:

| Oracle | Bất biến |
|---|---|
| Robustness | Malformed input không làm process chết ngoài chính sách |
| Strictness | Input sai grammar/schema bị reject, không diễn giải lại |
| Equivalence | Hai biểu diễn được định nghĩa là tương đương cho cùng kết quả |
| Isolation | Không truy cập dữ liệu hoặc hành động ngoài principal/tenant |
| Data/code separation | Input không đổi SQL/CLI/XPath/template query structure |
| Resource budget | CPU/RAM/latency/output/requests không vượt định mức |
| Confidentiality | Error/log/response không lộ secrets |
| State validity | Illegal transitions không dẫn tới privileged action |
| Recovery | Một testcase lỗi không làm trạng thái test sau bị nhiễm |

Một bug có thể tạo HTTP 200 hợp lệ nhưng thực hiện thao tác sai quyền. Do đó test cần cả DB mock query count, captured argv, policy evaluation outcome và response DTO fields.

## 16. Positive và negative tests phải đi cùng nhau

Một parser luôn trả `400` sẽ vượt mọi negative testcase nhưng ứng dụng vô dụng. Ngược lại, một parser luôn trả `200` sẽ qua positive testcase nhưng chấp nhận input sai.

Cặp thử nghiệm:

```text
Valid JSON, permitted user, valid resource -> expected success
Wrong JSON type -> 400/422, no sink
Valid JSON, wrong tenant -> 403/404, no unauthorized data
Malformed body -> 400, no side effect
Allowed special text -> preserved verbatim as data
Illegal state transition -> denied, no action
```

**Không coi security pass chỉ là “không crash” hoặc “trả 4xx”**. Cần test correctness cho traffic hợp lệ.

## 17. HTTP/1.1: message framing là security boundary

HTTP/1.1 có request line, headers, body và các quy tắc xác định ranh giới message. Một proxy và upstream server bất đồng về **framing** có thể dẫn tới request desynchronization.

Khi fuzz một HTTP/1.1 stack được phép:

- Message start line và method grammar.
- Header field names/values và control characters.
- `Content-Length` value type/range/duplication.
- `Transfer-Encoding` combinations/unsupported coding.
- Connection close semantics.
- Oversized headers và bodies.
- Pipeline/keep-alive boundaries.
- Proxy normalization/rewriting.

**Mục tiêu test** là một input ambiguous được xử lý nhất quán hoặc bị từ chối, không phải hướng dẫn khai thác request smuggling trên hệ thống bên ngoài.

## 18. CRLF và header parser differential

Ký tự CR/LF có vai trò cấu trúc trong HTTP/1.x header lines. Một header API an toàn phải từ chối control characters không hợp lệ.

Các test an toàn:

- Field name có ký tự ngoài token grammar.
- Header value chứa CR/LF được tạo qua API server.
- Duplicated security-critical headers.
- Mixed-case header names.
- Excessive header count/size.
- Header values có Unicode không đúng wire grammar.
- Upstream response headers do app tạo từ filename/user text.

Assertions:

- Không phát sinh **header mới do input value**.
- Không tạo response splitting.
- Không cho header user-defined thay trusted auth headers.
- Log control chars bằng structured escaping.
- Response không mang raw exception message.

Nếu gửi malformed raw HTTP bytes, chỉ dùng local proxy/server fixtures, vì nhiều HTTP clients tự normalize hoặc reject trước khi gửi.

## 19. Content-Length và Transfer-Encoding: không bỏ qua ambiguity

Ở HTTP/1.1, framing semantics có thể bị hiểu khác nhau giữa hai hop khi message mang thông tin chiều dài mâu thuẫn. Ví dụ khái niệm:

```text
Front-end nghĩ body kết thúc tại vị trí X
Back-end nghĩ body kết thúc tại vị trí Y
                     |
                     v
          Hai tầng bất đồng về ranh giới request
```

Một **defensive differential test** có thể:

1. Dựng corpus messages có framing mâu thuẫn trong mạng thử nghiệm cô lập.
2. Dùng proxy và backend versions thực.
3. Quan sát parser outcome từng hop qua instrumentation.
4. Assert không có message thứ hai bị tiêu thụ như request độc lập ngoài dự kiến.
5. Reject ambiguity ở edge và không chuyển tiếp dạng không chuẩn.
6. Không thử với production request queues hoặc host không thuộc quyền.

Không cần cung cấp chuỗi wire exploit cụ thể để nắm nguyên lý. Các cấu hình cần theo RFC HTTP và hành vi thư viện/server thực. **Không dùng một rule regex header thay một HTTP parser có kiểm chứng.**

## 20. Proxy vs application: differential oracle

Tạo một harness nội bộ:

```text
Generated raw request
       |
       +--> Parser A (gateway model)
       |
       +--> Parser B (application model)
       |
       v
Compare:
  normalized method/path/query/headers/body boundary
```

Nếu A và B bất đồng:

- Có thể cùng đúng theo hai contracts khác nhau; cần mô tả chuẩn/triển khai.
- Nếu B nhận đầu vào mà A đã định deny nhưng proxy lại chuyển tiếp, có risk.
- Nếu A quyết định access theo path khác B, có authorization mismatch.
- Nếu B nhận body khác A, schema validation có thể không áp trên data thực.
- Nếu output khác do harmless canonicalization, không gọi đó là vulnerability mà chưa có hậu quả.

**Differential finding phải được chuyển thành một security invariant**, ví dụ “cùng một request không thể chọn hai resource IDs khác nhau giữa authz và handler”.

## 21. HTTP/2: pseudo-headers và stream semantics

HTTP/2 không dùng text request line như HTTP/1.1; nó dùng binary frames, pseudo-headers và stream multiplexing.

Kiểm thử:

- Pseudo-header required/allowed/ordering theo message type.
- Header names lowercase và field validity theo HTTP/2.
- Forbidden connection-specific fields.
- Header list size và compressed header representation (HPACK).
- Stream lifecycle: open/half-closed/closed/reset.
- Flow-control window bounds.
- Content length consistency với DATA frames khi áp dụng.
- Trailers và context.
- H2 → H1 proxy translation, đặc biệt framing/headers.
- GOAWAY/reset/error handling.

Không xem HTTP/2 pseudo-headers là raw HTTP/1 request line rồi tự parse lại. H2→H1 translation cần một boundary contract và defensive regression tests sau khi nâng proxy.

## 22. HTTP/3 và QUIC: trạng thái phức tạp hơn không thay authz

HTTP/3 dùng QUIC và QPACK, khác HTTP/2 về transport/frame compression, nhưng vẫn phải bảo đảm:

- Pseudo-header semantics.
- Stream resets và cancellation.
- Header compression state.
- Request framing và body limits.
- Migration/retransmission không gây duplicate business side effects.
- H3 → H2/H1 gateway translation consistent.
- Anti-replay/idempotency cho các actions liên quan 0-RTT khi stack hỗ trợ.
- Authentication/authorization gắn đúng request/resource, không chỉ connection.
- Bounded streams/CPU/memory.
- Structured errors và logging privacy.

Fuzz ở cấp QUIC/H3 thường cần harness/library chuyên dụng và sandbox; bài này tập trung vào **test invariants**, không tạo packets phức tạp để tấn công mạng thật.

## 23. HTTP query: percent encoding, + và duplicate keys

Trong URL query, các khác biệt có thể gồm:

- `%2F` tương ứng slash sau percent decoding.
- `%25` tương ứng percent, có thể tạo alias nếu decode lần nữa.
- `+` được xem là space trong form-urlencoded contexts.
- Repeated key `role=user&role=admin` có thể thành first/last/array tùy parser.
- Invalid percent sequences hoặc UTF-8 replacement.
- Key names khác nhau trên wire nhưng đồng nhất sau decode.
- Query order/caching/signature canonicalization.

Test oracle:

1. Parser chấp nhận đúng grammar.
2. Không decode lại sau authorization.
3. Security-critical scalar keys reject duplicates hoặc có documented semantics.
4. Gateway/cache/app dùng **cùng canonical interpretation**.
5. Input encoded separator không chuyển thành path structure ngoài ý.
6. Logs không ghi raw URL có token.
7. Không lấy query `tenant` làm verified identity.

**URL component decoding khác HTML entity decoding và JSON parsing**; không áp một bộ “decode mọi thứ” để bảo mật.

## 24. JSON protocol fuzzing: syntax, schema và types

JSON có grammar chuẩn; nhưng business contract còn xác định fields, types và quyền.

Một seed hợp lệ:

```json
{"documentId":"DOC-42","sort":"created_newest","limit":20}
```

Mutations có giá trị:

- Thiếu dấu `}`, thiếu dấu phẩy hoặc string chưa đóng.
- Duplicate object keys.
- `documentId` thành number, null, array hoặc object.
- `limit` thành số âm, số rất lớn, fraction hoặc string.
- Nested objects sâu hơn policy.
- Array cực dài nhưng bounded trong harness.
- Unicode combining marks và escaped control characters.
- Unknown property.
- JSON string chứa ký tự giống SQL/XPath/template syntax.
- Trailing garbage sau một JSON document.

Assertions:

1. Invalid grammar → reject, không chuyển sang `eval` hay unsafe parser fallback.
2. Well-formed JSON nhưng sai schema → reject trước DB/tool sink.
3. Type đúng nhưng resource sai tenant → authz deny.
4. Valid special text được giữ nguyên như value, không thành query structure.
5. Size/depth limits hoạt động trước allocation lớn.
6. Error message không phản chiếu raw body hoặc secrets.

**Parse success chỉ chứng minh grammar JSON hợp lệ, không chứng minh authorization, field allowlist hoặc interpreter safety.**

## 25. Duplicate JSON keys và parser disagreement

Ví dụ JSON text có duplicate key:

```json
{"role":"viewer","role":"admin"}
```

Một số parsers giữ giá trị cuối, một số giữ đầu, một số reject nếu được cấu hình. Nếu gateway kiểm key đầu còn backend dùng key cuối, có **semantic differential**.

Các lựa chọn:

- Security-sensitive request contract reject duplicate names ở raw JSON decoding stage.
- Schema validator nhận object sau decode **không thể phát hiện** duplicate keys đã bị parser gộp.
- Nếu dùng `object_pairs_hook` (Python) hoặc streaming parser event API, reject duplicate ngay khi decode.
- Áp policy thống nhất ở gateway/app, và test sự khác biệt.
- Không để user tự khai `role`/`tenant` làm trusted identity dù parser thống nhất.

Một fuzz test nên assert **chính xác** “reject duplicate” nếu contract chọn như vậy, không chỉ đo 200/400 ngẫu nhiên.

## 26. JSON numbers, Unicode và canonicalization

Các trường hợp dễ tạo mismatch:

- Numeric IDs có leading zeros khi được biểu diễn dưới dạng **string**.
- Large integers vượt JavaScript safe integer precision.
- Exponents như `1e3` vs `1000` với numeric value.
- `-0` vs `0` theo business identity.
- Non-finite values (không thuộc JSON grammar chuẩn).
- Escaped surrogate pairs và invalid lone surrogates theo parser policy.
- Unicode NFC/NFD/casefold identities khác nhau.
- Duplicate keys sau Unicode normalization nếu policy normalize field names.

Test oracle:

- Nếu ID là string, không được tự đổi thành number.
- Nếu price/amount cần decimal precision, dùng typed decimal contract.
- Unicode normalization phải áp nhất quán trước create/lookup/authz.
- Reject invalid encoding theo protocol, không silent replacement tạo identity collision.
- Không encode/escape text bằng HTML trước khi JSON parse như một “bước bảo mật”.
- Khi xuất sang HTML script, JSON encoding cần bổ sung **HTML-script-safe escaping** theo sink.

## 27. XML/SOAP: grammar và parser security riêng

XML fuzzing cần thử:

- Malformed opening/closing tags.
- Namespace prefixes và default namespace.
- Attribute duplicates/invalid values.
- Unicode/encoding declaration mismatch.
- Unsupported DTD/DOCTYPE.
- Entity-reference handling.
- Unbounded nesting hoặc element count.
- Unexpected text/node types.
- SOAP envelope/body namespace mismatch.
- XInclude/XSLT/external resolver capabilities nếu pipeline có.

Security invariants:

1. DTD/external entity access bị chặn khi policy không cần.
2. Parser bị giới hạn bytes/depth/nodes/entities.
3. Schema validation có rules rõ.
4. XPath queries dùng variables hoặc typed traversal; không nối user text thành expression.
5. XML data không trở thành template/HTML source.
6. SOAP authentication và operation action phải được verify đúng.
7. XML parser và XSLT engine dùng policies riêng, không suy parser secure ⇒ XSLT secure.

**XXE, XPath injection và XML resource exhaustion là ba rủi ro có liên hệ nhưng không đồng nhất.**

## 28. LDAP và query protocols: typed data vs query expression

Một ứng dụng LDAP có thể nhận JSON input rồi dựng LDAP filter. Protocol fuzzing ở HTTP boundary chưa đủ nếu app làm:

```text
HTTP parsed username
       |
       v
String concatenation into LDAP filter
       |
       v
Directory query changes semantics
```

Test:

- Strings có `*`, `(`, `)`, `\` và NUL khi business cho phép.
- Missing/invalid username type.
- Unicode/charset transforms.
- Unknown search attribute names.
- Query result count, exact IDs và tenant/group scope.
- LDAP filter construction với API builder/escaping đúng grammar.
- Fail-closed behavior khi filter builder/directory service lỗi.

Không dùng JSON escaping thay LDAP filter escaping. Với dynamic search attribute, dùng server-owned allowlist. **Một LDAP query thành công không có nghĩa người gọi có quyền xem mọi entries trả về**.

## 29. Multipart/form-data: boundary và filename là hai bề mặt

Một multipart request bao gồm boundaries, part headers và bytes của mỗi part.

Mutations hữu ích:

- Boundary thiếu hoặc không khớp header.
- Truncated terminating delimiter.
- Part header sai grammar hoặc lặp.
- Duplicate form fields có security relevance.
- Một part không có `Content-Disposition` theo contract.
- Part filename chứa quotes, slash, backslash hoặc Unicode.
- Một part vượt byte limit.
- File declaration MIME không khớp actual content.
- Nhiều files khi endpoint chỉ cho một.
- Parts với order khác nhau nếu app phụ thuộc thứ tự.

Assertions:

- Parser không chấp nhận upload incomplete thành file đã tin cậy.
- Original filename chỉ là **metadata**, không quyết định filesystem path.
- Storage key server-generated, không dùng raw filename.
- Resource ID/tenant ownership validated và authorized.
- Không dùng MIME/extension tự tuyên bố làm bằng chứng file có thể execute an toàn.
- Reject oversized/unsupported parts trước expensive parsing.
- Cleanup temporary files nếu parser lỗi.
- Không log file contents.

**Multipart framing fuzzing và file/path traversal testing cần được kết hợp theo workflow thực**, không chỉ test parse thành công.

## 30. Content-Encoding và decompression budget

Một HTTP request có thể dùng compression mà server hỗ trợ theo policy. Rủi ro xuất hiện khi validator đo **wire bytes** nhưng downstream nhận **decoded bytes lớn hơn nhiều**.

Test:

- Valid compressed payload nhỏ.
- Corrupted compressed stream.
- Declared vs actual encoding mismatch.
- Compressed tiny bytes → decoded bytes vượt policy (dùng fixture nhỏ tới gần ngưỡng, không zip bomb thật).
- Truncated stream.
- Unsupported encoding.
- Multiple encodings khi contract cho phép, theo order được định nghĩa.
- Decoder timeout/cancellation.

Assertions:

1. Có cap **cả compressed và decompressed bytes**.
2. Không auto-fallback parser raw khi decompress lỗi.
3. Không cho một compressed body tạo object graph quá sâu.
4. HTTP 413/415/400 theo convention.
5. No DB/tool/file side effects khi decode thất bại.
6. Metrics ghi size class/reason code hữu hạn.

**Giới hạn đầu vào không đủ nếu expansion ở lớp tiếp theo không bị giới hạn**.

## 31. WebSocket: handshake và frame validation

WebSocket gồm HTTP handshake rồi trao đổi frames theo trạng thái connection.

Fuzz trong sandbox:

- Handshake thiếu/invalid fields.
- Unsupported subprotocol.
- Truncated frame hoặc invalid length.
- Masking rules tùy hướng client/server.
- Fragmentation/continuation rules.
- Control-frame size/fragmentation constraints.
- Invalid UTF-8 trong text message.
- Binary vs text message confusion.
- Ping/pong/close sequence.
- Repeated reconnect và expired session.
- Oversized message sau reassembly.

Đặc biệt, một message hợp lệ về JSON có thể được gửi **trước authentication**. Fuzz state machine phải chứng minh server reject privileged action nếu handshake/session chưa được xác minh.

**Transport connection established không đồng nghĩa người gửi được quyền thực hiện mọi message type.**

## 32. Stateful WebSocket fuzzing

Mô hình:

```text
DISCONNECTED
   |
   v
CONNECTED_UNAUTH
   | AUTH valid
   v
AUTHENTICATED
   | SUBSCRIBE authorized resource
   v
SUBSCRIBED
   | LOGOUT / EXPIRED
   v
RESTRICTED / CLOSED
```

Chuỗi testcase:

1. `ACTION` ngay sau connect → reject.
2. `AUTH` invalid → không chuyển sang AUTHENTICATED.
3. `AUTH` valid → có session có scope.
4. `SUBSCRIBE` resource của tenant khác → deny.
5. `LOGOUT` rồi `ACTION` → reject.
6. Reconnect với stale token → theo expiry policy.
7. Message fragmented/truncated → không thực thi action nửa chừng.
8. Repeat same command → idempotency hoặc reject duplicate theo contract.
9. Concurrent messages → no privilege state race.

Oracle cần biết **tác động business**: không có subscription đến private channel, DB write hay tool call khi sequence chưa được phép.

## 33. gRPC/Protocol Buffers: typed framing không đồng nghĩa safe input

gRPC thường dùng HTTP/2 cùng Protobuf framing. Test cần xem:

- Message length prefix/truncation.
- Protobuf wire-type mismatches.
- Unknown fields và compatibility behavior.
- Missing fields/default values.
- Repeated fields cực nhiều.
- Nested messages/depth limits.
- Invalid enum values.
- Unary vs streaming calls.
- Deadlines/cancellation.
- Metadata headers/authentication.
- Compression và decoded-byte limits.

Security invariants:

- Missing/unknown fields không tự biến thành privileged default.
- Bypass authorization qua một gRPC method mới không được phép.
- Streaming consumer validate từng message/sequence.
- Protobuf typed values vẫn cần domain validation và resource authz.
- Client-controlled field không chuyển thành SQL identifier/operator/CLI option.
- Retry không duplicate transaction ngoài ý.

**Fuzz Protobuf bytes và fuzz typed message values là hai lớp khác nhau**; dùng cả hai nếu service xử lý untrusted clients.

## 34. GraphQL: parsing, complexity và authorization

GraphQL có grammar riêng bên trong HTTP JSON. Một request có thể hợp lệ JSON nhưng sai GraphQL syntax, hoặc hợp lệ cả hai nhưng làm query quá nặng.

Fuzz:

- GraphQL document parse errors.
- Operation name/variables mismatch.
- Unknown fields/arguments.
- Nested selection depth/breadth.
- Alias repetition và fragments.
- Nullable/required variables.
- Int/Float/string coercion.
- Pagination limits.
- Field-level authorization.
- Batch/multi-operation behavior theo server contract.

Không chỉ assert HTTP 200/400: GraphQL thường có thể trả `errors` trong body với status khác nhau tùy implementation.

Quan trọng:

- Resolver phải bind DB values, không nối GraphQL variable thành SQL.
- Query complexity/depth/cost limit.
- Authorization cho từng field/resource, không chỉ root query.
- Alias và batching không được nhân số lần thực hiện privileged actions ngoài policy.
- Errors không trả secrets/stack traces.

## 35. Authentication token và session protocol

Một fuzz case có thể thay token header hoặc sequence theo trạng thái:

- Thiếu token.
- Token malformed/truncated.
- Unknown issuer/audience.
- Expired token fixture.
- Signature invalid (test keys).
- Token hợp lệ của tenant B dùng để truy cập resource A.
- Cache/mTLS identity mismatch.
- Logout/reconnect rồi dùng token cũ.
- Rate-limit/auth service timeout.

**Không tự đưa secret credentials thật vào corpus.** Dùng test-only keypair/session fixture.

Bất biến:

1. No identity → no protected action.
2. Invalid signature → no protected action.
3. Policy indeterminate → fail closed.
4. Wrong resource scope → deny.
5. Auth failure không fallback lấy `userId` từ body/query.
6. Timeout không làm middleware gọi downstream handler.
7. Logs không chứa raw bearer token.

## 36. Authorization oracle: kết quả phải gắn với resource

Một parser có thể pass tất cả tests mà service vẫn có BOLA/IDOR.

Fixture:

```text
Tenant A owns DOC-A1
Tenant B owns DOC-B1

Principal A:
  GET DOC-A1 → allow
  GET DOC-B1 → deny
Principal B:
  GET DOC-B1 → allow
  GET DOC-A1 → deny
```

Khi fuzz ID encoding, query duplication, URL path segments hay JSON variants, assert:

- Action dùng **canonical document ID đã authorize**.
- Không có path/tenant alias dẫn đến resource khác.
- Response không có metadata ngoài quyền.
- DB access/query scope đã được kiểm.
- Cache keys không trộn tenants.
- Event/job không enqueue nếu bị deny.
- Error mapping 403/404 theo policy, không leak existence.

**Không tin vào chỉ một biến `tenantId` trong request body như nguồn identity**.

## 37. Stateful fuzzing: giao thức của nghiệp vụ

Ngoài WebSocket, workflow HTTP cũng có state:

```text
CREATE_DRAFT → SUBMIT → APPROVE → EXECUTE → CLOSE
```

Security questions:

- Có thể `EXECUTE` trước `APPROVE`?
- Có thể approve record ngoài tenant?
- Retry `EXECUTE` có duplicate side effect?
- Có thể sử dụng token trước phiên đăng nhập?
- Có thể thay resource ID giữa validation và use?
- Có thể submit một draft đã close?
- Khi backend timeout, client có biết outcome unknown không?
- Có nhiều connection nhưng chung session state không?

Một stateful fuzzer sinh **chuỗi hành động**, không chỉ messages độc lập. Oracle có thể mô hình hóa expected state và kiểm DB/queue sau từng bước.

## 38. State machine: mô tả hợp lệ và không hợp lệ

Một ứng dụng nội bộ có actions:

| Trạng thái | Event | Kỳ vọng |
|---|---|---|
| New | Submit valid | Submitted |
| New | Execute | Reject |
| Submitted | Approve by authorized actor | Approved |
| Submitted | Approve by untrusted actor | Reject |
| Approved | Execute once | Executed |
| Approved | Execute duplicate | Idempotent/no extra effect |
| Executed | Submit | Reject |
| Any | Invalid/oversized message | Reject, state unchanged |

Trong test harness, nên có **model state** độc lập với target implementation. Nếu model lấy trạng thái từ chính API mà không có verification, có thể chỉ tái hiện bug của target.

## 39. Replay, retries và idempotency

Một request hợp lệ về giao thức vẫn có thể nguy hiểm nếu bị replay sau khi đã thành công.

Fuzz:

- Gửi cùng idempotency key hai lần.
- Đổi body nhưng giữ key.
- Giữ body nhưng đổi principal/tenant.
- Retry sau simulated timeout.
- Retry sau commit nhưng trước response.
- Parallel duplicate requests.
- Token expiry giữa các retries.

Expected:

- Không thực hiện hai lần hành động không-idempotent.
- Idempotency key scope theo principal/action/resource.
- Không lấy kết quả operation tenant A cho tenant B.
- Khi commit outcome unknown, có status/reconciliation path.
- Side effects vượt SQL transaction được bảo vệ bằng outbox/compensation.
- DoS budgets cho replay storms.

**Fuzzer gửi nhiều requests không có nghĩa service nên mặc định cho mọi retry tiếp tục**.

## 40. Race và message ordering

Có bug chỉ xuất hiện khi:

- Hai AUTH messages race.
- Logout và privileged action cùng lúc.
- Permission revoke giữa authorization và execution.
- Nhiều WebSocket messages cùng ghi state.
- Streaming request bị cancel khi worker đang process.
- Duplicate upload chunks đến khác thứ tự.
- Gateway retries sau upstream timeout.

Để kiểm:

1. Test concurrency có giới hạn.
2. Instrument transaction IDs và stage barriers.
3. Không dùng wall-clock sleep làm oracle duy nhất.
4. Assert DB state và number of committed side effects.
5. Re-run nhiều seeds và giữ reproducibility.
6. Dùng per-resource locks/version checks khi policy yêu cầu.
7. Khi không chứng minh exact outcome, ghi `unknown`, không giả “blocked”.

Race bugs không nhất thiết là injection, nhưng có thể làm **việc giải nghĩa/authz xảy ra trên trạng thái khác với lúc thực hiện sink**.

## 41. Differential fuzzing: thiết kế so sánh đúng

Để so hai implementations A/B, cần chuẩn hóa **thứ thực sự muốn so**:

```text
Input bytes
  ├── Parser A → result A
  └── Parser B → result B

Compare:
  accepted/rejected
  method
  canonical path segments
  query key/value mapping
  header boundary
  body bytes consumed
  error class
```

Không so response text thô nếu A/B có timestamp/order/random request IDs khác nhau. Hãy lấy **typed normalized observation**.

Một mismatch có thể là:

- Khác spec version.
- Khác parser policy hợp lệ.
- Bug có tác động bảo mật.
- Instrumentation sai.
- Invalid input không thuộc contract chung.

**Chỉ escalation khi chứng minh disagreement vượt qua một security boundary**, ví dụ policy layer authorize resource X còn sink sử dụng Y.

## 42. Metamorphic testing: không cần biết mọi output chính xác

**Metamorphic relation** mô tả một biến đổi input mà kết quả phải có quan hệ dự đoán.

Ví dụ đúng nếu contract cho phép:

- Thay thứ tự JSON object properties không đổi ý nghĩa.
- Chuyển một số characters thành JSON escapes tương đương không đổi data value.
- Thay uppercase/lowercase percent hex digits không đổi decoded bytes.
- Đổi header field-name case trong protocol mà names case-insensitive không đổi semantics.
- Thay XML namespace prefix nhưng giữ cùng namespace URI không đổi selected nodes.
- Thêm unknown property **phải reject** nếu schema strict; không có relation “giữ nguyên kết quả” trong trường hợp này.
- Đổi tenant ID **phải đổi authorization outcome** nếu resource không thuộc tenant đó.

**Metamorphic tests chỉ đúng trong phạm vi equivalence mà protocol/business policy thực sự định nghĩa**, không ép mọi đầu vào được “normalize” thành tương đương.

## 43. Grammar-based generation vs unguided byte mutation

Một JSON parser có thể cần grammar-aware generator để tới được nested type bugs:

```text
valid UTF-8
  -> complete JSON document
  -> nested object schema
  -> authz scope
  -> query builder
```

Nếu chỉ flip bytes, 99% inputs có thể bị reject ở UTF-8/JSON parse, không chạm query builder.

Một chiến lược:

1. Sinh valid messages theo schema.
2. Inject một invalid property hoặc type mỗi lần.
3. Giữ context authenticated test actor.
4. Giữ size/resource budgets.
5. Capture code coverage/behavior.
6. Đưa mutation vào các boundary fields.
7. Test error path không fallback broad behavior.
8. Giữ cả corpus valid và invalid cho regression.

Điều này cũng áp dụng cho HTTP/2 frames, Protobuf messages và multipart parts.

## 44. Downstream interpreter safety: kiểm bằng cấu trúc

Một protocol fuzzer bảo vệ Injection Prevention khi oracle đo sink:

| Sink | Quan sát có ích | Bất biến |
|---|---|---|
| SQL | Query template ID, binds, DB row IDs | Input không đổi SQL structure |
| NoSQL | Server-owned operator tree | Client không điều khiển operators |
| Shell/CLI | Executable path + argv | Không shell evaluation, flags bounded |
| LDAP/XPath | Fixed expression + bound variables | Text không thành grammar |
| Template | Template source ID + context | Text không được compile như source |
| HTML/DOM | DOM tree/encoder state | Text không thành active markup |
| URL fetch | Parsed origin/IP/redirect target | Egress chỉ đến approved destinations |
| HTTP headers | Structured header API output | Không CRLF splitting |
| Log/CSV | Structured records/formula policy | Data không đổi log rows/formulas |

Fuzzer nên ghi **schema của operation**, không log raw secrets. Có thể sử dụng mocks/instrumented adapters để xác nhận query template không đổi cho mọi value đã được accept.

## 45. Dữ liệu hợp lệ có thể chứa cú pháp của một ngôn ngữ khác

Tên người dùng hoặc document title có thể chứa:

```text
O'Reilly
2 < 3
select from notes
{{ sample }}
a/b
C++
```

Đó có thể chỉ là **văn bản hợp lệ** theo business contract. Test mong đợi:

- Query SQL sử dụng bound parameter.
- XPath/LDAP dùng variable binding/escaping đúng grammar.
- Template truyền text làm data, không compile.
- HTML dùng text node/encoding.
- Filename là metadata, không arbitrary path.
- JSON serializer bảo toàn string.
- CSV export không khiến value thành spreadsheet formula theo policy.

**Không đo security bằng số ký tự “nguy hiểm” bị xóa**. Chống injection đúng nghĩa là giữ text ở vai trò dữ liệu.

## 46. Parser-failure fallback phải fail closed

Một pattern xấu:

```text
Strict parser rejects input
      |
      v
Compatibility fallback decodes differently
      |
      v
Unvalidated data enters sink
```

Test cố ý làm parser chính reject rồi assert:

- Không fallback sang unsafe YAML/Pickle/eval.
- Không retry SQL bằng string concatenation nếu binding lỗi.
- Không bỏ tenant predicate khi query builder lỗi.
- Không biến failed HTML sanitizer thành raw HTML render.
- Không cho authz timeout thành Permit.
- Không ghi/upload partial file đã parse lỗi.
- Không thực thi tool call nếu policy unavailable.
- HTTP status phản ánh lỗi theo contract, nhưng test **cả side effects**.

## 47. Coverage-guided fuzzing: hiểu đúng tín hiệu

Coverage-guided fuzzers tối ưu số code paths/edges được chạm. Nhưng **nhiều coverage không tự đồng nghĩa có nhiều security coverage**.

Ví dụ:

- Một nhánh parse lỗi có 100 lines không quan trọng bằng một nhánh cho phép cross-tenant read.
- Có thể đạt 100% line coverage nhưng không có test duplicate header semantics.
- Fuzzer có thể bỏ qua authz nếu seed chỉ gửi anonymous requests.
- Network parser stack ở proxy không được instrument bởi app-only coverage.
- Success path không kiểm actual selected resource.

Do đó track song song:

1. Code/edge coverage ở component target.
2. Protocol-state coverage.
3. Schema field/type/boundary coverage.
4. Security-gate execution counts.
5. Exact resource/side-effect invariants.
6. Known-bug regression coverage.
7. Corpus stability và reproducibility.

## 48. Chọn fuzz target đúng cấp

Một số mục tiêu:

- **Pure parser:** một hàm `ParseMessage([]byte)` — dễ chạy nhanh, có coverage, sanitizer.
- **Codec pair:** serialize→parse round-trip.
- **Request pipeline:** HTTP router + schema + authz bằng mocks.
- **Proxy/backend pair:** differential parsing trong local network.
- **Stateful service:** nhiều calls với fake database.
- **Worker:** queue message decoder + job processor.
- **Response parser:** client SDK xử lý malformed server replies.

Nên bắt đầu từ **pure parser** để tìm lỗi nhanh, sau đó integration-level fuzz những security invariants cần nhiều tầng. Không nhất thiết chạy mọi fuzz engine chống toàn bộ production deployment trong mỗi commit.

## 49. Corpus minimization và reproducible seeds

Khi phát hiện bug:

1. Ghi seed/PRNG version/tool version.
2. Lưu minimal input đã redact.
3. Giữ parser/gateway/framework config versions.
4. Cô lập test case lặp lại trên local target.
5. Giảm bớt fields/frames mà invariant vẫn fail.
6. Phân biệt nondeterministic concurrency từ deterministic parser bug.
7. Tạo regression test với expected outcome.
8. Sửa code và xác nhận bug không còn.
9. Giữ corpus trong CI.
10. Không đưa session tokens/PII vào crash artifacts.

**Một crash khó tái hiện trên production network không phải phép chứng minh tốt bằng một testcase tối thiểu, cô lập và chạy lại được.**

## 50. Tạo giao thức giả lập nhỏ để thực hành

Để học fuzzing một cách an toàn, hãy xây một **toy protocol** chạy hoàn toàn trong bộ nhớ:

```text
MSG <length-as-decimal>\n<payload-bytes>
```

Quy tắc:

1. Prefix bắt buộc là `MSG `.
2. Độ dài là chữ số ASCII, không dấu cộng/trừ.
3. Chỉ chấp nhận một chữ số `0` hoặc số không có leading zero.
4. Kết thúc dòng header bằng byte LF.
5. Payload có đúng số bytes đã khai báo.
6. Tổng payload không vượt 256 bytes.
7. Không được có bytes dư sau payload.
8. Header không vượt 16 bytes.
9. Parser không diễn giải payload thành SQL/HTML/query.
10. Một packet chỉ chứa **một frame**.

Ví dụ:

```text
MSG 5
hello
```

Đó là **5 bytes** payload. String UTF-8 có dấu có thể dùng nhiều bytes hơn số ký tự hiển thị. Toy protocol này **không đại diện HTTP framing**, chỉ giúp luyện fuzzing mà không phát request bất thường tới mạng.

## 51. Python: parser strict có bounded input

Một implementation tự chứa:

```python
class FrameError(ValueError):
    pass

MAX_PAYLOAD = 256
MAX_HEADER = 16

def parse_frame(raw: bytes) -> bytes:
    if not isinstance(raw, bytes):
        raise FrameError("Frame must be bytes")

    if len(raw) > MAX_HEADER + MAX_PAYLOAD:
        raise FrameError("Frame is too large")

    position = raw.find(b"\n")
    if position < 0 or position > MAX_HEADER:
        raise FrameError("Invalid frame header")

    header = raw[:position]
    if not header.startswith(b"MSG "):
        raise FrameError("Invalid prefix")

    digits = header[4:]
    if not digits or not digits.isdigit():
        raise FrameError("Invalid length field")

    # bytes.isdigit() on ASCII byte values here excludes
    # Unicode decimal digits; each byte must be 0x30..0x39.
    if len(digits) > 1 and digits.startswith(b"0"):
        raise FrameError("Non-canonical length")

    length = int(digits)
    if length > MAX_PAYLOAD:
        raise FrameError("Payload limit exceeded")

    payload = raw[position + 1:]
    if len(payload) != length:
        raise FrameError("Declared length mismatch")

    return payload

def encode_frame(payload: bytes) -> bytes:
    if not isinstance(payload, bytes):
        raise FrameError("Payload must be bytes")
    if len(payload) > MAX_PAYLOAD:
        raise FrameError("Payload limit exceeded")
    return b"MSG " + str(len(payload)).encode("ascii") + \
           b"\n" + payload
```

Đặc điểm:

- Reject malformed framing, không tự sửa length field.
- Không parse hai frames trong một call.
- Bytes payload có thể chứa LF/NUL; được coi là data vì length xác định boundary.
- Dùng `MAX_PAYLOAD` để không allocate lượng dữ liệu lớn.
- Không gọi `decode` trên payload; một **layer tiếp theo** sẽ quyết định payload format.
- Không có side effect file/network/DB.
- Với stream transport thật, cần parser đọc incremental và state machine riêng; đoạn này chỉ nhận **một full frame**.

## 52. Python pytest: unit tests cho frame parser

```python
import pytest

def test_valid_empty_and_text_payload():
    assert parse_frame(b"MSG 0\n") == b""
    assert parse_frame(b"MSG 5\nhello") == b"hello"

@pytest.mark.parametrize("raw", [
    b"",
    b"MSG 1",              # Missing LF
    b"MSG -1\nx",         # Negative length
    b"MSG 01\nx",         # Leading zero
    b"MSG 1\n",           # Missing byte
    b"MSG 1\nxy",         # Extra byte
    b"BAD 1\nx",          # Wrong prefix
    b"MSG 999\n" + b"a",  # Oversized declaration
    b"MSG one\nx",        # Non-numeric length
    b"MSG 1\nx\n"         # Trailing content
])
def test_invalid_frames_fail_closed(raw):
    with pytest.raises(FrameError):
        parse_frame(raw)

def test_unicode_length_is_bytes():
    payload = "đ".encode("utf-8")
    assert len(payload) > 1
    assert parse_frame(encode_frame(payload)) == payload
```

Các tests trên kiểm **framing**, không kiểm JSON/SQL injection. Nhưng framing strict là điều kiện để bảo đảm downstream sẽ nhận **đúng payload** mà validator đã kiểm.

## 53. Hypothesis: property-based tests cho parser

Ví dụ dùng `hypothesis` trong Python:

```python
from hypothesis import given, settings, strategies as st

@settings(max_examples=300, deadline=None)
@given(st.binary(min_size=0, max_size=MAX_PAYLOAD))
def test_frame_round_trip(payload):
    frame = encode_frame(payload)

    assert parse_frame(frame) == payload
    assert encode_frame(parse_frame(frame)) == frame

@settings(max_examples=500, deadline=None)
@given(st.binary(min_size=0, max_size=512))
def test_arbitrary_frame_does_not_escape_error_contract(raw):
    try:
        payload = parse_frame(raw)
    except FrameError:
        return

    assert isinstance(payload, bytes)
    assert len(payload) <= MAX_PAYLOAD
```

Tại sao cần cả hai?

- Round-trip chứng minh encoder/decoder phù hợp với valid payloads.
- Random raw bytes kiểm parser không ném unhandled exceptions như `IndexError`/`OverflowError` trong miền bounded.
- Nếu test bắt `except Exception` rồi ignore, nó sẽ che cả lỗi lập trình và property gần như vô nghĩa.
- `deadline=None` không thay performance tests; dùng budget riêng.
- Hypothesis thu nhỏ failing input (shrinking) để tạo reproduction dễ đọc.
- Không bảo đảm tìm hết mọi race/binary parser bug; cần coverage/fault tests khác.

## 54. Metamorphic test với biến đổi length

Một tính chất khác:

> Nếu frame hợp lệ có declared length N, đổi duy nhất length thành N+1 mà không thêm payload phải bị reject.

Ví dụ:

```python
def test_length_disagreement_is_rejected():
    raw = encode_frame(b"abc")
    assert raw == b"MSG 3\nabc"

    invalid = raw.replace(b"MSG 3\n", b"MSG 4\n", 1)

    with pytest.raises(FrameError):
        parse_frame(invalid)
```

Tương tự:

- Thêm một byte sau payload → reject trailing garbage.
- Xóa một byte payload → reject truncation.
- Đổi prefix → reject.
- Thêm leading zero → reject theo canonical grammar.
- Thay LF trong payload → vẫn là data nếu length khớp.
- Đổi byte payload bất kỳ, giữ length → parser vẫn accept nếu không có layer payload validation.

Những quan hệ này là **oracle cho framing semantics**. Không áp rule “bất kỳ thay byte đều phải reject”; binary payload hợp lệ có thể chứa mọi byte.

## 55. JSON trên toy frame: parser nhiều lớp

Giả sử payload của frame bắt buộc là UTF-8 JSON object:

```text
Wire bytes
    |
    v
parse_frame -> bytes payload
    |
    v
Strict UTF-8 decode
    |
    v
JSON parser with duplicate-key policy
    |
    v
Typed schema validator
    |
    v
Authorized action builder
```

Ví dụ decoder tránh duplicate keys:

```python
import json

def reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result

def parse_json_payload(frame: bytes):
    payload = parse_frame(frame)

    try:
        text = payload.decode("utf-8", errors="strict")
        obj = json.loads(
            text,
            object_pairs_hook=reject_duplicate_pairs
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise FrameError("Invalid JSON payload") from exc
    except ValueError as exc:
        raise FrameError("Invalid JSON object keys") from exc

    if not isinstance(obj, dict):
        raise FrameError("JSON object required")

    if set(obj.keys()) != {"documentId", "query"}:
        raise FrameError("Unexpected JSON fields")

    if not isinstance(obj["documentId"], str):
        raise FrameError("Invalid documentId type")
    if not isinstance(obj["query"], str):
        raise FrameError("Invalid query type")

    return obj
```

Cần bổ sung **domain validation** thực (ID pattern/length, query length, Unicode, authorization) trước khi có DB/sink call. Với Python JSON parser, non-finite constants có thể được nhận theo default behavior dù không thuộc JSON chuẩn; nếu yêu cầu strict RFC JSON, cấu hình `parse_constant` để reject (phần sau).

**Schema validation diễn ra sau parse, nhưng raw byte cap và UTF-8 strict checks không được bỏ qua**.

## 56. Python JSON strict non-finite numbers và nested limits

Trong Python, `json.loads` mặc định có thể chấp nhận `NaN` và `Infinity` theo extension behavior. Để reject:

```python
def reject_constant(token):
    raise ValueError("Non-standard JSON number")

obj = json.loads(
    text,
    object_pairs_hook=reject_duplicate_pairs,
    parse_constant=reject_constant
)
```

Nhưng lưu ý:

- `parse_constant` xử lý NaN/Infinity/-Infinity token extensions; không thay validation của mọi numeric range.
- Length/depth/nodes budget vẫn phải có ở parser/downstream schema (không chỉ raw byte cap).
- Một JSON object có `{"limit": 999999999}` hợp lệ syntax nhưng sai business range.
- Một number 64-bit có thể vượt JavaScript safe-integer precision ở client.
- Nếu cần canonical JSON cho signatures, đó là **protocol-specific canonicalization**, không chỉ sort keys tùy tiện.
- Không parse một JSON string value thêm lần nữa thành object/SQL syntax nếu field contract không yêu cầu.

## 57. Test JSON payload security gate với side-effect spy

Một test integration định hướng:

```python
from unittest.mock import Mock
import pytest

def handle_frame(frame, repo, principal):
    obj = parse_json_payload(frame)

    # A real app would validate ID grammar, query length
    # and principal/resource authorization here.
    if principal is None or not principal.can_search:
        raise PermissionError("Not authorized")

    return repo.search(
        document_id=obj["documentId"],
        query_text=obj["query"],
        tenant_id=principal.tenant_id
    )

def test_invalid_frame_never_calls_repo():
    repo = Mock()
    principal = Mock(can_search=True, tenant_id="A")

    with pytest.raises(FrameError):
        handle_frame(b"MSG 4\nx", repo, principal)

    repo.search.assert_not_called()
```

**Quan trọng:** ví dụ `handle_frame` là skeleton cho test thứ tự xử lý, **chưa phải application security implementation hoàn chỉnh**. Resource authorization cần xác minh documentId thuộc tenant và search policy, không chỉ `can_search`. Repository phải dùng parameterized queries/typed DSL.

Nên có thêm tests:

- Valid frame + non-JSON payload → no repo call.
- Duplicate key → no repo call.
- Wrong field type → no repo call.
- Principal no permission → no repo call.
- Wrong-tenant document ID → no scoped results.
- Valid request with special text → query builder vẫn dùng binds.

## 58. Go fuzzing: target cho pure parser

Go hỗ trợ fuzz testing trong `testing`. Khi ứng dụng có `ParseFrame` và `EncodeFrame` tương ứng:

```go
package protocol

import (
    "bytes"
    "testing"
)

func FuzzParseFrame(f *testing.F) {
    f.Add([]byte("MSG 0\n"))
    f.Add([]byte("MSG 5\nhello"))
    f.Add([]byte("MSG 3\nab"))

    f.Fuzz(func(t *testing.T, raw []byte) {
        if len(raw) > 1024 {
            t.Skip()
        }

        payload, err := ParseFrame(raw)
        if err != nil {
            return
        }

        if len(payload) > 256 {
            t.Fatal("accepted oversized payload")
        }

        encoded := EncodeFrame(payload)
        roundTrip, err := ParseFrame(encoded)
        if err != nil {
            t.Fatalf("encoded frame rejected: %v", err)
        }

        if !bytes.Equal(payload, roundTrip) {
            t.Fatal("round-trip mismatch")
        }
    })
}
```

`ParseFrame`/`EncodeFrame` ở đây là **hàm do dự án Go cung cấp**; code là skeleton fuzz test để gắn vào parser implementation thật. Nếu `EncodeFrame` trả `([]byte,error)` trong API thực, phải kiểm error tương ứng.

Thực hành:

- Seed cả valid/near-valid.
- Assert invariants, không chỉ panic detection.
- Giữ input cap.
- Tách crash corpus khỏi PII.
- Không gọi network/DB production trong fuzz target.
- Có integration tests ngoài pure parser.

## 59. JavaScript: decoder/encoder contracts và property tests

Với một custom parser trong Node.js, có thể dùng `node:test` và assertion đơn giản:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

function makeFrame(payload) {
  if (!Buffer.isBuffer(payload) || payload.length > 256) {
    throw new Error("Invalid payload");
  }

  const header = Buffer.from(
    "MSG " + payload.length + "\n",
    "ascii"
  );

  return Buffer.concat([header, payload]);
}

test("frame length is byte length", () => {
  const payload = Buffer.from("Tiếng Việt", "utf8");
  const frame = makeFrame(payload);

  assert.ok(frame.includes(Buffer.from("\n")));
  assert.ok(payload.length > "Tiếng Việt".length);
  assert.ok(frame.subarray(frame.indexOf(10) + 1)
    .equals(payload));
});

test("oversized payload rejected", () => {
  assert.throws(
    () => makeFrame(Buffer.alloc(257)),
    /Invalid payload/
  );
});
```

Đây là unit test encoder, **chưa fuzz decoder**. Để fuzz, dùng property-based library tương thích runtime hoặc corpus loop có giới hạn rồi gọi parser thật.

Tránh biến test corpus thành nguồn kết nối network không được phép. JavaScript `String.length` đếm UTF-16 code units, không phải bytes; với wire lengths dùng `Buffer.byteLength` hoặc `Buffer.length`.

## 60. Stateful testing với reference model

Một stateful harness có thể làm:

```text
referenceState = UNAUTHENTICATED

for event in generatedSequence:
    expected = model.transition(referenceState, event)
    observed = sandboxService.send(event)

    assert observed.allowed == expected.allowed
    assert observed.resourceScope == expected.resourceScope
    assert sideEffects == expected.sideEffects

    referenceState = expected.nextState
```

Bất biến quan trọng:

- Trước AUTH valid: mọi protected action bị reject.
- Sau LOGOUT: session không còn quyền.
- Wrong tenant: không có resource access.
- Sau malformed frame: protocol state không tự thành AUTHENTICATED.
- Duplicate EXECUTE: không có duplicate business outcome.
- Retry sau timeout: không có unsafe replay.
- Out-of-order messages: reject theo contract và không mutate state.

Đây là pseudocode, không phải một fuzzer hoàn chỉnh; implementation phải dùng fake principal/DB và deterministic time khi có thể.

## 61. Differential harness: chuẩn hóa observation trước so sánh

Ví dụ một observation object:

```json
{
  "parser": "gateway-vX",
  "accepted": true,
  "method": "POST",
  "routeId": "documents.search",
  "queryKeys": ["sort", "limit"],
  "bodyLength": 84,
  "authDecision": "not_evaluated"
}
```

Ở backend có thể có:

```json
{
  "parser": "backend-vY",
  "accepted": true,
  "method": "POST",
  "routeId": "documents.search",
  "queryKeys": ["sort", "limit"],
  "bodyLength": 84,
  "authDecision": "permit"
}
```

Không so field `authDecision` khi gateway chưa chạy policy; so **những semantics chung** như method, canonical route, query key interpretation và body framing, rồi test authz tại tầng tương ứng.

Nếu một tầng reject sớm, downstream có thể **không có observation** và đó là behavior mong muốn. Harness phải phân biệt “not reached” với “reached but timeout”.

## 62. Crash triage: giảm mẫu và tìm root cause

Một fuzzer báo crash không đủ thông tin. Quy trình:

1. Xác minh testcase chạy trên đúng artifact/build version.
2. Rerun isolated local với cùng seed.
3. Kiểm input có PII/secret không; redact trước chia sẻ.
4. Phân loại: panic/crash, memory violation, timeout, mismatch, unauthorized side effect.
5. Minimize input, nhưng giữ invariant fail.
6. Kiểm code path và parser/state transitions.
7. Phân biệt target OOM do harness config với OOM do input đáng lẽ được reject.
8. Dùng ASan/UBSan hoặc tools phù hợp cho native code; không suy chúng phát hiện business authz bug.
9. Thêm regression test nhỏ.
10. Xác minh fix không tạo fail-open fallback.

Cần ghi **khả năng tái hiện, tác động bảo mật và phạm vi**. Một crash trong một process có thể là availability risk, còn unauthorized data read thường nghiêm trọng dù không crash.

## 63. Observability: structured events thay raw request dumps

Ví dụ event nội bộ:

```json
{
  "eventType": "protocol.fuzz.rejected",
  "testRunId": "run-local-42",
  "protocol": "toy-frame",
  "parserStage": "framing",
  "reasonCode": "DECLARED_LENGTH_MISMATCH",
  "inputBytesBucket": "0-256",
  "result": "rejected",
  "resourceAction": "none"
}
```

Chỉ dùng server-owned/bounded values cho metrics labels: `protocol`, `stage`, `reasonCode`. Không dùng:

- Raw URL/query.
- User token/email/IP.
- File name do user cung cấp.
- Raw SQL/LDAP/XPath expression.
- Request ID cho mỗi metric time series.
- Full header/body payload.
- Exception message thô.

Nếu cần evidence, lưu minimized corpus với access controls và retention; test corpus cũng phải được scan secrets. Raw malformed bytes có thể gây log forging nếu không được serialize đúng.

## 64. Cách phân biệt expected reject và security bug

Một testcase bị từ chối không phải luôn là finding.

| Kết quả | Diễn giải |
|---|---|
| 400 khi JSON malformed | Thường đúng |
| 422 khi field sai type | Thường đúng nếu schema policy |
| 403/404 khi sai tenant | Đúng khi không có side effects |
| 503 khi PDP unavailable | Có thể đúng về security nhưng là availability incident |
| 500 khi parser gặp crash | Có thể là robustness bug |
| 200 nhưng trả node tenant khác | Security failure |
| 200 nhưng DB query dùng raw input làm SQL source | Injection risk dù chưa leak |
| 204 nhưng job vẫn enqueue trái quyền | Security failure |
| 500 rồi retry bằng admin role | Fail-open recovery bug |
| Độ trễ cao nhưng không 5xx | Resource exhaustion signal |

**Điểm quyết định là semantics và hậu quả**, không chỉ response code.

## 65. Không biến fuzzing thành một cuộc tấn công làm hại hệ thống

Những giới hạn cần thực thi kỹ thuật:

- Allowlist target hosts và loopback network.
- Test tenants/accounts/keys tách khỏi production.
- Max packets/requests, bytes, concurrency và run time.
- Cấm external callbacks hoặc file reads thực.
- Không sử dụng real API keys/cookies trong seeds.
- Egress block và DNS restrictions.
- Dummy email/SMS/payment providers.
- CPU/memory/disk quotas.
- Bounded log and crash artifact sizes.
- Safe cleanup cho files/DB state.
- Monitoring resource exhaustion và automatic stop.
- Explicit approval cho scope rộng hơn.

Một test lỗi validation không cần gửi hàng triệu request để có ý nghĩa. **Việc kiểm tra injection không trao quyền dùng mọi kỹ thuật tấn công đối với mục tiêu ngoài scope.**

## 66. Case study: gateway và backend hiểu URL khác nhau

### Bối cảnh

Một ứng dụng có routes `/api/public/documents/{id}` và `/api/private/documents/{id}`. Gateway kiểm quyền theo parsed URL; backend dùng router có cách diễn giải percent encoding và dot segments khác nhau sau một lần nâng cấp.

### Mô hình fuzz an toàn

1. Tạo seed URLs hợp lệ cho public/private resource IDs giả.
2. Biến đổi từng yếu tố: percent encoding, separator, case, dot segments.
3. Gửi chỉ qua local gateway/backend sandbox.
4. Ghi canonical route và resource ID ở **từng hop**.
5. Assert rằng nếu hai hop không thống nhất về resource thì request bị reject trước protected sink.
6. Xác minh service **luôn authorize resolved resource**, không chỉ raw URL prefix.
7. Giữ failing input đã tối giản và redact trong regression corpus.

### Điều có thể kết luận

Nếu gateway coi request thuộc tài nguyên X và backend chọn Y, đó là **parser differential cần review**. Để kết luận security impact, cần chứng minh chênh lệch có thể vượt qua một access-control boundary hoặc thay resource được sử dụng. Một mismatch vô hại theo policy không tự là exploit.

**Bài học:** Fuzz đúng không chỉ hỏi hai parser có khác nhau, mà hỏi **quyền được xác định trên đối tượng nào và sink thực sự nhận đối tượng nào**.

## 67. Case study: duplicate JSON key làm lệch interpretation

Một request body trong corpus:

```json
{"documentId":"DOC-A1","documentId":"DOC-B1","query":"report"}
```

Gateway có thể reject duplicate keys trong khi một downstream JSON parser giữ giá trị cuối, nếu hai tầng có contract không đồng nhất.

Bài test cần:

- Bắt raw duplicate keys **trước** khi decoder gộp thành object.
- Reject duplicate scalar fields quan trọng theo contract.
- Assert không có DB query/file lookup khi input bị reject.
- Test một body không trùng key vẫn chạy đúng.
- Xác định `documentId` vẫn được authorize theo verified principal, kể cả khi parse thành công.
- Không dùng user-provided `tenant` làm nguồn identity.
- Đồng bộ parser/config versions giữa edge và backend.

**Duplicate key policy khác với XPath/SQL query binding**, nhưng hai vấn đề có thể xếp chồng: parser nhận object sai rồi query builder lại sử dụng raw fields làm cú pháp.

## 68. Case study: WebSocket reconnect trước khi auth hoàn tất

Một WebSocket service cho phép subscribe thông báo tài liệu. Nếu state machine coi connection open là authenticated, một message `SUBSCRIBE` trước `AUTH` có thể dẫn tới leak.

Stateful fuzz sequences:

```text
CONNECT → SUBSCRIBE
CONNECT → AUTH invalid → SUBSCRIBE
CONNECT → AUTH valid A → SUBSCRIBE document B
CONNECT → AUTH valid A → LOGOUT → SUBSCRIBE
CONNECT → AUTH pending → SUBSCRIBE
CONNECT → AUTH valid A → RECONNECT stale token
```

Expected invariants:

- No verified identity → no protected subscription.
- Invalid/expired token → no protected subscription.
- Tenant A không nhận dữ liệu của tenant B.
- Authz timeout là Indeterminate, không Permit.
- Logout/close hủy capability theo policy.
- Không có background fanout đến unauthorized connection.
- Retry/multiple subscribe không nhân đôi side effects.

**Điểm được fuzz là chuỗi chuyển trạng thái hợp lệ hoặc bất hợp lệ**, không cần payload chứa cú pháp đặc biệt.

## 69. Case study: multipart filename được dùng làm storage key

Một file upload API parse multipart thành công, nhưng downstream lấy `originalFilename` làm path lưu file.

Lỗi nằm ở **trust boundary từ metadata sang filesystem path**. Test:

1. Multipart hợp lệ với dummy text file phải thành công.
2. Wrong/truncated boundary phải reject và cleanup temp files.
3. Filename có slash/backslash/quotes/Unicode vẫn **chỉ là metadata**.
4. Server tạo storage key/ID độc lập với filename.
5. Không file nào được ghi ngoài test storage namespace.
6. Upload/download đều kiểm tenant/resource quyền.
7. HTTP Content-Disposition dùng structured header serializer.
8. Size/multipart part count/decoded-byte budget được áp.

Một parser chấp nhận ký tự đặc biệt trong filename không nhất thiết là bug; **dùng metadata làm tên path có quyền** mới là hành vi cần ngăn.

## 70. Case study: GraphQL trả 200 nhưng dữ liệu không hợp lệ

Một GraphQL handler có thể trả HTTP 200 và body:

```json
{
  "data": null,
  "errors": [{"message":"Validation failed"}]
}
```

Nếu fuzz oracle chỉ xem HTTP status thì bỏ qua lỗi nghiệp vụ. Với GraphQL cần:

- Parse và phân loại `errors` vs `data`.
- Kiểm field-level authorization cho từng resolver.
- Bound query complexity/depth/aliases/batch.
- Kiểm valid variables trở thành **DB bound values**, không raw SQL/NoSQL structure.
- Không lộ private fields trong partial result.
- Redact exceptions và stack trace trong error extensions.
- Theo dõi per-operation logical outcomes.

**Protocol-aware oracle phải hiểu tầng kết quả người dùng quan sát**, không chỉ HTTP transport.

## 71. Bài tập: bảng differential results giả định

| Corpus group | Cases | Gateway accept | Backend accept | Mismatch cần xem |
|---|---:|---:|---:|---:|
| Canonical paths | 100 | 100 | 100 | 0 |
| Percent variants | 100 | 90 | 85 | 5 |
| Duplicate query keys | 100 | 0 | 20 | 20 |
| Invalid UTF-8 | 100 | 0 | 0 | 0 |
| Oversized header | 100 | 0 | 0 | 0 |

Dữ liệu ở bảng **được tạo để minh họa**, không phải kết quả thử trên một sản phẩm nào.

Cần trả lời:

1. Tại sao 20 mismatches ở duplicate query keys cần review trước?
2. Backend có thật sự nhận những requests gateway đã reject không, hay chỉ là hai hàm parser độc lập?
3. Những keys bị lặp có ảnh hưởng action/resource/tenant không?
4. Nếu một parser nhận và parser kia reject do policy khác nhau, có nhất thiết là vulnerability không?
5. Có thể tính “khả năng exploit” từ tổng số mismatches chia corpus size không?

Định hướng: **không** được coi mismatch ratio như exploit probability. Điều tra phải xác định **giao thức, tuyến truyền, quyền và side effect**; mismatch chỉ là tín hiệu.

## 72. CI/CD: độ sâu test theo giai đoạn

Một kế hoạch:

```text
Pull request
  -> deterministic regression tests
  -> quick bounded parser fuzz
  -> business/security invariants

Nightly in isolated staging
  -> longer coverage-guided runs
  -> stateful and differential protocol fuzzing
  -> minimization + triage

Release candidate
  -> proxy/router/codec version compatibility
  -> authn/authz and resource-scope regressions
  -> sign-off for protocol changes
```

Thiết lập:

- Reproducible seed, compiler/runtime/parser versions.
- Không có production tokens/PII.
- Time/CPU/RAM/disk/request caps.
- Egress blocked và fake payment/email/storage providers.
- Không silently bỏ qua test thất bại.
- Test result và crash artifacts có retention/access policy.
- Dùng CI gate cho confirmed invariants; infra flakiness có category riêng.
- Chạy lại khi nâng framework/proxy/JSON/XML parser.
- Regression cases trước đây từng fail phải được giữ.

## 73. Ma trận kiểm thử theo lớp

| Layer | Positive | Negative hoặc boundary | Oracle |
|---|---|---|---|
| Framing | Canonical header/body | Truncated, length mismatch | Exact bytes or reject |
| Encoding | Valid UTF-8 | Malformed bytes | Strict parse |
| URL | Canonical ID | Encoded separators/double-encode | Same authorized resource |
| HTTP headers | Valid tokens | CRLF, duplicate critical fields | No splitting/spoof |
| JSON | Typed DTO | Duplicate key, wrong type/depth | Strict schema, no sink |
| XML | Valid no-DTD document | DTD, malformed, over-depth | No external resolution |
| Multipart | Valid one-part upload | Boundary and filename variants | No arbitrary path |
| WebSocket | AUTH then ACTION | ACTION before AUTH | No unauthorized effect |
| gRPC | Valid Protobuf | Unknown enum/invalid wire field | Controlled error |
| GraphQL | Scoped query | Deep aliases, field auth failure | Bounded cost/no leak |
| Database | Bound values | Query builder failure | No raw-query fallback |
| Output | Encoded JSON/HTML | Special text/control values | Data remains data |
| Replay | Valid operation once | Duplicate/out of order | No duplicate side effect |
| Telemetry | Bounded error codes | Raw control/secret input | No log/metric injection |

**Tất cả testcase hợp lệ không nhất thiết phải bị reject**. Mục tiêu là có một contract cụ thể cho từng biến thể.

## 74. Metrics cho fuzz campaign

Theo dõi riêng:

- Protocol state transitions covered.
- Unique parser branches/edges.
- Valid cases reaching business paths.
- Security-gate decision coverage.
- Reproducible crashes và invariant violations.
- Failing case minimization quality.
- Time-to-reproduce/triage.
- Confirmed cross-tenant, wrong-resource hoặc wrong-sink side effects.
- False positives do harness/tooling.
- CPU/RAM/bytes và test runtime budget.
- Regression cases mới.
- Differential findings đã phân loại.

Không coi số lượng requests đã phát, số HTTP 500 hoặc số mismatches là điểm chất lượng bảo mật duy nhất. Một single wrong-resource read đáng ưu tiên hơn hàng nghìn rejection cases không có hậu quả.

## 75. Hiểu nhầm thường gặp

### “Fuzzing chỉ tìm crash”

Không. Nó có thể phát hiện parser mismatch, fail-open, state bugs, authorization leakage và DoS.

### “100% malformed inputs bị reject nghĩa là an toàn”

Không. Cần positive test, correctness ở business layer và authz oracle.

### “HTTP 200 không thể là injection”

Sai. Một biểu thức SQL/XPath bị thay đổi nhưng hợp lệ có thể trả 200 và dữ liệu sai phạm vi.

### “Có protobuf/typed JSON thì không thể injection”

Sai. Typed values vẫn có thể bị nối vào SQL/LDAP/XPath/CLI/template ở downstream.

### “Một parser khác output chứng minh exploit”

Không. Phải xác định khác biệt có thật sự vượt security boundary.

### “WAF ở edge đã fuzz thì backend khỏi cần kiểm”

Không. Backend còn có domain policy, parser và sink riêng; worker có thể không qua edge.

### “Corpus càng lớn càng tốt”

Không. Trọng tâm là coverage, oracle, giới hạn và reproducibility.

### “Fuzz target có thể dùng API keys production làm seed”

Không. Dùng keys/data test, tách egress và kiểm soát artifacts.

### “Input đã normalize thì không cần output encoding”

Không. SQL/NoSQL/HTML/headers/CSV có grammar khác nhau.

### “HTTP timeout bảo đảm operation không commit”

Không. Phải test idempotency, reconciliation và side effects riêng.

## 76. Quy trình code review

1. Xác định protocol versions, transport, framing, codecs và parser libraries.
2. Liệt kê entrypoints: HTTP, WebSocket, gRPC, SOAP, queue, files.
3. Vẽ dataflow từ raw input đến validator/authz/interpreter.
4. Xác định message schema và state machine hợp lệ.
5. Ghi rõ decode/canonicalization owner từng tầng.
6. Xác định resource/tenant identity từ trusted principal.
7. Tìm API sinks: SQL/NoSQL/LDAP/XPath/CLI/template/HTML/header.
8. Review corpus valid/near-valid/malformed distribution.
9. Review mutation operators và field boundaries.
10. Review oracle: exact resource IDs, query structure, no side effects.
11. Review authn/authz coverage và missing/expired session cases.
12. Review multi-hop/differential comparison semantics.
13. Review size/depth/CPU/RAM/network quotas.
14. Review network egress, dummy dependencies và cleanup.
15. Review logging/privacy/corpus retention.
16. Review crash triage/minimization.
17. Review test determinism, false positives và infrastructure failures.
18. Review coverage của parser states và security guards.
19. Review CI nightly/PR budgets và release gating.
20. Review upgrade process, ownership và incident remediation.

## 77. Checklist triển khai

- [ ] Chỉ fuzz targets được sở hữu hoặc được cấp quyền.
- [ ] Có documented protocol grammar/framing/state semantics.
- [ ] Có valid, near-valid và invalid corpus seeds.
- [ ] Có size/depth/time/CPU/memory/request limits.
- [ ] Không lưu production credentials/PII trong corpus.
- [ ] Có fuzz bytes và grammar-aware typed messages khi phù hợp.
- [ ] Có tests HTTP framing, header controls/duplicates, URL encoding.
- [ ] Có JSON duplicate keys, numeric/UTF-8, type confusion tests.
- [ ] Có XML DTD/XXE/XPath binding tests nếu pipeline dùng XML.
- [ ] Có multipart boundary/filename/storage-key tests khi upload.
- [ ] Có WebSocket/gRPC/GraphQL message/state/cost tests khi sử dụng.
- [ ] Authn/authz luôn kiểm action và actual resource, không chỉ session existence.
- [ ] Tenant/resource ID oracles kiểm đúng objects được truy cập.
- [ ] Missing/invalid policy không mở quyền.
- [ ] SQL/NoSQL/LDAP/XPath values tách khỏi cú pháp.
- [ ] OS executable/argv không do raw request ghép thành shell.
- [ ] Template input không thành template source.
- [ ] Output encoding theo sink, kể cả khi body parse hợp lệ.
- [ ] No cross-tenant data leaks/side effects sau 4xx/5xx.
- [ ] Retry/idempotency/cancellation có assertions.
- [ ] Differential tests so typed normalized interpretations.
- [ ] Metamorphic relations đúng contract.
- [ ] Parser errors không fallback unsafe.
- [ ] Network egress và real external side effects bị chặn.
- [ ] Artifacts có redaction, retention và reproducible seeds.
- [ ] Crash/invariant failures được minimize và giữ regression tests.
- [ ] Có PR smoke fuzz và deeper isolated CI runs.
- [ ] Chạy regression khi nâng proxy/parser/framework.
- [ ] Metrics/log labels bounded, không raw input/secrets.
- [ ] Findings phân biệt mismatch, potential bug và confirmed impact.

## 78. Liên hệ với các nhóm injection

| Nhóm | Điểm fuzz có ích | Biện pháp cần xác minh |
|---|---|---|
| SQL injection | JSON typed strings, query keys, URL parameters | Prepared statements, identifier allowlist |
| NoSQL injection | Nested JSON/operator-shaped objects | Typed DSL, server-owned operator keys |
| OS command/argument | Filenames, flags, CLI operand types | Fixed executable/argv, operand policy |
| LDAP/XPath injection | Special-value strings trong protocol đúng | Query binding/escaping theo grammar |
| SSTI/template | Input text qua nhiều parser | Trusted template source, data binding |
| XSS/HTML | Text từ JSON/XML vào DOM | Contextual output encoding, safe DOM APIs |
| SSRF/URL injection | URL/IDNA/redirect/proxy differences | Origin/IP/redirect policy, egress |
| CRLF/header injection | Framing/header control chars | Structured header APIs and parser |
| CSV formula injection | Export values | Spreadsheet formula-safe policy |
| XXE/deserialization | XML DTD/deep nested messages | Strict parser/resource limits |
| Regex ReDoS | Validator grammars và boundary lengths | Safe regex/engine, bounded inputs |
| Prompt injection | Tool-call messages và untrusted content | Tool authorization, instruction/data separation |
| BOLA/IDOR | Resource ID aliases, wrong tenant, replay | Per-resource authorization |
| Resource DoS | Compression/framing/state exhaustion | Quotas, backpressure, deadlines |

## 79. Tổng kết

**Protocol fuzzing** kiểm thử có hệ thống cách ứng dụng nhận, giải mã và sử dụng messages trong nhiều biểu diễn/trạng thái. Nó đặc biệt hữu ích khi một request đi qua **nhiều parser**, hoặc một typed field sau đó được đưa vào interpreter khác.

Sáu nguyên tắc:

1. **Hiểu giao thức trước khi fuzz:** framing, grammar, encoding, state, authentication và consumer.
2. **Kết hợp valid và invalid cases:** nếu chỉ gửi garbage, fuzzer khó đến business/security boundaries.
3. **Test đúng invariant:** resource IDs, authorization, side effects, query structure, budgets và privacy — không chỉ status.
4. **Dùng kỹ thuật phù hợp:** grammar/stateful/differential/metamorphic/property-based/coverage-guided theo rủi ro.
5. **Giữ data khỏi syntax:** parameterize, typed query DSL, safe DOM, structured headers, fixed argv, context-aware encoding.
6. **Chạy trong sandbox có giới hạn và lưu regression:** reproducible seeds, minimal fixtures, egress controls, bounded resources, CI gates.

```text
Protocol contract → bounded corpus → generator/mutator
    → isolated parser/service → structural and security oracles
    → minimize → fix → regression tests
```

Mục tiêu của protocol fuzzing không phải tạo càng nhiều request gây lỗi càng tốt, mà là **chứng minh dữ liệu và trạng thái không tin cậy không thể khiến hệ thống hiểu nhầm ranh giới thông điệp, dùng sai tài nguyên, vượt quyền hoặc diễn giải dữ liệu thành lệnh và cú pháp ngoài ý muốn**.



