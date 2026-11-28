# Input fuzz testing

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích fuzz testing và vai trò của nó trong xác minh bề mặt tấn công; chọn đúng input surface, parser và trust boundary để kiểm thử; thiết kế harness, seed corpus, mutation strategy và test oracle; phân biệt coverage-guided, mutation-based, generation-based, property-based và protocol-aware fuzzing; phát hiện crash, memory corruption, parser differential, resource exhaustion và lỗi logic; đồng thời triage, tái hiện, sửa lỗi và đưa fuzzing vào CI/CD một cách an toàn. Bạn cũng sẽ biết cách giới hạn phạm vi, bảo vệ dữ liệu và dịch vụ, quản lý finding và chứng minh remediation bằng regression test.

## 1. Fuzz testing là gì?

**Fuzz testing (fuzzing)** là kỹ thuật tự động tạo, biến đổi hoặc phát lại nhiều đầu vào khác nhau để quan sát cách một chương trình xử lý chúng. Mục tiêu là tìm hành vi bất thường mà test case được viết thủ công có thể bỏ sót, chẳng hạn crash, exception không được xử lý, memory corruption, parser disagreement, trạng thái không nhất quán hoặc tiêu thụ tài nguyên vượt giới hạn.

Fuzzer có thể tạo input ngẫu nhiên, biến đổi input hợp lệ, sinh dữ liệu theo grammar/schema hoặc khám phá đường thực thi dựa trên coverage. Input được đưa vào một **target** (hàm, parser, API, service hoặc protocol implementation) thông qua một **harness** (môi trường gọi target và kiểm tra kết quả). Một **oracle** quyết định hành vi nào được xem là lỗi.

Luồng khái quát:

~~~text
Seed corpus / input model
        |
        v
Mutation or generation engine
        |
        v
Input normalization and limits
        |
        v
Harness -> Target under test
        |
        v
Crash / sanitizer / invariant / timeout / coverage
        |
        v
Triage -> Minimize -> Reproduce -> Fix -> Regression corpus
~~~

Fuzzing không thay thế unit test, integration test, code review, threat modeling hoặc penetration test. Nó bổ sung một cách khám phá input space rộng và khó dự đoán.

## 2. Vì sao fuzz testing quan trọng với attack surface?

Attack surface có nhiều điểm nhận dữ liệu từ bên ngoài hoặc từ thành phần khác: API, file upload, message queue, webhook, protocol, parser, import/export, configuration, archive, image, document, token và RPC. Mỗi điểm vào đều có thể nhận dữ liệu không đầy đủ, sai định dạng, bất thường hoặc được tạo có chủ đích.

Fuzzing hỗ trợ:

- Tìm input validation thiếu hoặc không nhất quán.
- Phát hiện parser crash, memory safety bug và lỗi xử lý boundary value.
- Tìm khác biệt giữa gateway, proxy, framework và backend khi diễn giải cùng một input.
- Kiểm tra giới hạn kích thước, độ sâu, số phần tử, timeout và concurrency.
- Phát hiện state machine xử lý sai thứ tự message hoặc retry.
- Kiểm tra các giả định trong trust boundary và data flow.
- Tìm lỗi trong thư viện, codec và dependency được dùng bởi nhiều service.
- Tạo regression corpus để ngăn lỗi tái xuất hiện.

Một parser được gọi từ public API có thể là entry point quan trọng. Một parser chỉ nhận message nội bộ vẫn cần được kiểm tra nếu producer khác có thể publish dữ liệu hoặc workload bị compromise có thể ghi vào queue.

## 3. Phân biệt fuzzing với các kỹ thuật kiểm thử khác

| Kỹ thuật | Cách tiếp cận | Vai trò bổ sung |
|---|---|---|
| Unit test | Kiểm tra case được viết rõ | Xác nhận hành vi mong đợi và regression |
| Boundary testing | Kiểm tra giá trị biên đã chọn | Bao phủ các giới hạn đã biết |
| Property-based testing | Sinh dữ liệu và kiểm tra property/invariant | Tìm phản ví dụ cho quy tắc tổng quát |
| Fuzz testing | Sinh/biến đổi nhiều input và quan sát hành vi | Khám phá case chưa được dự đoán |
| Static analysis | Phân tích source/bytecode mà không chạy target | Phát hiện pattern rủi ro và data flow |
| Dynamic analysis | Quan sát chương trình khi chạy | Phát hiện lỗi runtime, memory và behavior |
| Penetration testing | Kiểm tra exploitability trong scope được duyệt | Đánh giá đường tấn công thực tế |

Property-based testing và fuzzing có thể kết hợp. Một property như “parse rồi serialize không làm thay đổi giá trị chuẩn hóa” có thể được kiểm tra trên hàng nghìn input được sinh tự động.

## 4. Thuật ngữ cơ bản

- **Target:** hàm, binary, service, endpoint hoặc protocol implementation được kiểm tra.
- **Harness:** code hoặc môi trường đưa input vào target, cấu hình state và quan sát output.
- **Seed corpus:** tập input ban đầu, thường gồm input hợp lệ và đại diện cho các nhánh quan trọng.
- **Mutation:** biến đổi seed bằng cách chèn, xóa, thay byte, đổi field hoặc thay cấu trúc.
- **Generation:** tạo input từ grammar, schema, model hoặc constraint.
- **Coverage:** mức độ code/branch/state được thực thi trong lần fuzzing.
- **Feedback:** tín hiệu giúp fuzzer chọn input tiếp theo, ví dụ coverage mới hoặc crash.
- **Oracle:** quy tắc phát hiện hành vi sai.
- **Crash artifact:** input tối thiểu hoặc input gây lỗi được lưu để tái hiện.
- **Corpus minimization:** loại input dư thừa mà vẫn giữ coverage/behavior cần thiết.
- **Reproducer:** lệnh, harness, seed và cấu hình để tái hiện finding.
- **Flaky finding:** lỗi không tái hiện ổn định do race, timing, environment hoặc nondeterminism.

## 5. Xác định phạm vi và quy tắc an toàn

Fuzzing có thể tạo lượng lớn request hoặc input bất thường. Trước khi chạy, xác định rõ target, môi trường, cường độ và tác động được phép.

Scope tối thiểu:

- Target, phiên bản, build ID và owner.
- Environment: local, dedicated test, staging hoặc production được phê duyệt rõ ràng.
- Entry point, route, protocol, parser và downstream dependency.
- Source identity và credential test.
- Data classification; chỉ dùng synthetic hoặc dữ liệu đã được phê duyệt.
- Giới hạn request rate, concurrency, payload size, CPU, memory và thời lượng.
- Network egress và destination được phép.
- Điều kiện dừng, rollback, người trực và kênh liên lạc.
- Vị trí lưu corpus, crash artifact, log và retention.

Nguyên tắc an toàn:

- Chỉ fuzz hệ thống do tổ chức sở hữu hoặc đã được cho phép bằng văn bản.
- Ưu tiên target local/container cô lập hoặc test environment chuyên dụng.
- Không fuzz public service của bên thứ ba hoặc Internet-wide target.
- Không dùng dữ liệu khách hàng, credential thật hoặc secret thật làm seed.
- Không để test tự động gửi email, thanh toán, xóa dữ liệu hoặc kích hoạt side effect thật.
- Chặn egress không cần thiết và dùng test identity có quyền tối thiểu.
- Có resource quota, timeout, rate limit và kill switch.
- Không chạy payload gây phá hoại ngoài scope; mục tiêu là quan sát xử lý input, không gây gián đoạn.

Nếu chỉ có production để kiểm tra, ưu tiên review cấu hình, harness offline, canary endpoint hoặc test synthetic có giới hạn và change approval. Không mặc định rằng “fuzz nhẹ” là an toàn.

## 6. Chọn input surface

Bắt đầu từ inventory entry point và data flow. Xác định nơi bytes hoặc structured input đi vào parser/handler.

| Input surface | Ví dụ | Đặc điểm cần fuzz |
|---|---|---|
| HTTP/API | Path, query, header, body, cookie | Encoding, method, duplicate field, size, schema |
| File upload/import | JSON, XML, YAML, PDF, image, archive | Parser, compression, metadata, nesting, truncation |
| Authentication | Token, JWT, SAML/OIDC response, session blob | Encoding, claim, signature boundary, expiry, parser |
| Network protocol | TLS framing, custom binary protocol | Length, state transition, fragmentation, malformed frame |
| Messaging | Queue event, webhook, RPC message | Schema, ordering, duplicate, replay, version |
| Database boundary | Query parameter, serialized field, migration input | Type, encoding, constraint, transaction invariant |
| Configuration | YAML/TOML/JSON/env/config file | Unknown key, type, nesting, default, precedence |
| Archive/document | ZIP/TAR, office document, media container | Entry count, path, compression, malformed structure |
| CLI/IPC | Argument, environment, pipe, local socket | Quoting, delimiter, length, state, permissions |
| Cloud integration | Event payload, metadata response, policy document | Trust context, schema, pagination, size, retry |

Không chỉ fuzz endpoint public. Một file được đưa vào worker, message từ partner hoặc configuration được nạp lúc startup cũng có thể là attack surface.

## 7. Ưu tiên target

Không thể fuzz mọi thứ cùng lúc. Chọn target theo rủi ro và khả năng quan sát.

Yếu tố ưu tiên:

- Mức độ exposure: Internet, partner, internal, privileged hoặc local.
- Độ nhạy cảm của asset downstream.
- Độ phức tạp của parser/protocol và số dependency.
- Quyền của process/worker xử lý input.
- Lịch sử bug, CVE, crash hoặc incident.
- Khả năng input được attacker kiểm soát.
- Số service dùng chung parser/library.
- Khả năng tạo harness và oracle ổn định.
- Mức độ ảnh hưởng nếu target crash hoặc tiêu thụ tài nguyên.

Ưu tiên parser public xử lý file hoặc token có quyền cao hơn một helper nội bộ ít exposure. Tuy nhiên, thư viện dùng chung cho nhiều service có thể có blast radius lớn và cần fuzz ở cấp library.

## 8. Các phương pháp fuzzing

### 8.1. Mutation-based fuzzing

Mutation-based fuzzer bắt đầu từ seed và biến đổi input:

- Bit/byte flip, insertion, deletion và duplication.
- Thay delimiter, encoding, length hoặc magic value.
- Thay số, string, null, boolean và enum.
- Thay thứ tự field hoặc lặp field.
- Cắt input ở nhiều offset.
- Ghép đoạn từ nhiều seed.
- Thay boundary value và ký tự Unicode.

Ưu điểm là đơn giản, tận dụng input thực tế và thường giữ được cấu trúc đủ để parser đi sâu. Nhược điểm là mutation ngẫu nhiên có thể phá cấu trúc quá sớm và không vượt được validation phức tạp.

### 8.2. Generation-based fuzzing

Generation-based fuzzer tạo input từ grammar, schema hoặc model. Ví dụ, sinh JSON theo schema API, message theo protobuf descriptor hoặc request theo state machine.

Ưu điểm:

- Sinh được nhiều input hợp lệ để đi sâu vào business logic.
- Kiểm soát được type, field và dependency giữa field.
- Có thể tập trung vào tổ hợp boundary value.

Nhược điểm là cần xây dựng và duy trì grammar/schema; nếu model quá giống implementation, có thể bỏ sót sai lệch trong parser.

### 8.3. Coverage-guided fuzzing

Coverage-guided fuzzer đo code path/branch được thực thi và ưu tiên input tạo coverage mới. Đây là cách hữu ích với parser, codec và library có harness ổn định.

Coverage không phải thước đo hoàn chỉnh của security. Một nhánh được chạy không có nghĩa logic đúng; code coverage cao không chứng minh mọi state hoặc authorization path đã được kiểm tra.

### 8.4. Grammar-aware và structure-aware fuzzing

Fuzzer hiểu cấu trúc input có thể thay đổi field hoặc node mà vẫn giữ định dạng hợp lệ. Ví dụ JSON AST mutation, XML tree mutation hoặc protocol message mutation.

Kết hợp cả input hợp lệ và input sai cấu trúc để kiểm tra:

- Parser acceptance/rejection.
- Schema validation.
- Semantic validation.
- Error handling và resource limit.
- Khác biệt giữa parser trước và sau gateway.

### 8.5. Stateful/protocol fuzzing

Một protocol có thể phụ thuộc thứ tự message và trạng thái session. Stateful fuzzer tạo chuỗi thao tác thay vì một input độc lập.

Ví dụ:

~~~text
Connect -> Authenticate -> Create resource -> Update -> Close
~~~

Biến thể có thể gồm gửi update trước authenticate, duplicate create, close lặp lại, token hết hạn giữa flow hoặc message đến sai thứ tự. Chỉ kiểm tra trong environment test và với resource giả.

### 8.6. Differential fuzzing

Differential fuzzing đưa cùng input vào hai implementation hoặc hai phiên bản và so sánh kết quả. Nó hữu ích để tìm parser disagreement giữa proxy và backend, giữa runtime version hoặc giữa serializer và deserializer.

Khác biệt không tự động là vulnerability. Cần xác định semantics mong đợi, normalization và liệu disagreement có thể tạo bypass, data corruption hoặc security boundary mismatch.

### 8.7. Property-based fuzzing

Property-based testing sinh nhiều giá trị và kiểm tra invariant. Ví dụ:

- Parse input hợp lệ không crash.
- Serialize rồi parse lại giữ cùng giá trị chuẩn hóa.
- Parser từ chối dữ liệu vượt giới hạn.
- Authorization không bao giờ cho phép tenant A đọc resource tenant B.
- Một operation idempotent không tạo side effect trùng khi retry.

Property cần độc lập với implementation để tránh test chỉ xác nhận lại cùng lỗi.

## 9. Thiết kế harness

Harness quyết định fuzzing có đi đến đúng code path và cho kết quả đáng tin cậy hay không.

Harness nên:

- Nhận input theo interface chuẩn, ví dụ byte array hoặc message object.
- Reset state giữa các lần chạy nếu target cần trạng thái sạch.
- Khởi tạo dependency giả hoặc test fixture.
- Gọi target với timeout/resource limit.
- Bắt exception dự kiến nhưng không che crash bất thường.
- Kiểm tra invariant và output.
- Không gọi hệ thống bên ngoài hoặc side effect thật.
- Có thể tái hiện bằng một input duy nhất.
- Ghi build ID, target version và seed ID.

Một harness kém có thể che lỗi bằng cách bắt mọi exception rồi trả success, hoặc gây false positive do state từ input trước còn tồn tại. Cần kiểm tra harness trước khi chạy campaign dài.

### 9.1. Harness cho parser

Parser thường là target tốt vì có thể chạy in-process, không cần network và dễ kiểm soát input. Một harness cơ bản cần gọi parser, kiểm tra output contract và giải phóng resource.

Pseudocode:

~~~text
fuzz_one(input_bytes):
    if len(input_bytes) > MAX_INPUT:
        return

    result = parser.parse(input_bytes)
    if result is accepted:
        assert result conforms to documented invariants
    else:
        assert rejection is controlled and does not leak secrets
~~~

Không bắt mọi lỗi rồi bỏ qua. Crash, sanitizer finding, timeout hoặc invariant violation cần được giữ lại để triage.

### 9.2. Harness cho API

API harness có thể gọi handler trực tiếp trong test app hoặc gửi request đến service chuyên dụng. Ưu tiên in-process khi muốn tốc độ và kiểm soát; dùng integration harness khi cần kiểm tra gateway, auth middleware, serialization hoặc network boundary.

API harness cần:

- Test tenant/user và credential giả.
- Database/storage/queue sandbox.
- Cleanup hoặc transaction rollback.
- Request rate/concurrency limit.
- Không gửi email, thanh toán hoặc webhook thật.
- Kiểm tra status, response schema, side effect và audit event.

### 9.3. Harness cho parser native

Với parser native hoặc memory-unsafe, dùng build có sanitizer, symbol và debug information. Tách process nếu crash có thể làm dừng test runner; giới hạn memory/CPU và lưu input gây lỗi.

## 10. Seed corpus

Seed corpus tốt giúp fuzzer đi vào nhiều code path hơn.

Nguồn seed:

- Input hợp lệ từ schema/spec và test fixture.
- Input tối thiểu cho từng message/format.
- Input bao phủ từng version hoặc feature.
- Regression test từ bug đã sửa.
- Synthetic sample đại diện cho dữ liệu thật nhưng không chứa PII/secret.
- Edge case được viết thủ công.
- Protocol sequence hợp lệ.

Seed nên nhỏ, đa dạng và được phân loại. Không đưa log hoặc file khách hàng trực tiếp vào corpus. Loại bỏ credential, token, metadata định danh và dữ liệu không cần thiết.

Quản lý corpus:

- Gắn ID, format, source, version và expected behavior.
- Hash file để nhận diện duplicate.
- Minimize input nhưng giữ đặc trưng cần thiết.
- Review seed trước khi commit.
- Tách corpus công khai, nội bộ và nhạy cảm.
- Retain crash reproducer theo policy.
- Theo dõi kích thước và thời gian chạy của corpus.

## 11. Mutation strategy và boundary value

Mutation hiệu quả cần bao phủ cả lỗi cú pháp, cấu trúc và ngữ nghĩa.

Nhóm mutation:

- **Length:** 0, 1, giới hạn tối đa, vượt giới hạn, length mismatch.
- **Encoding:** UTF-8 lỗi, Unicode normalization, null byte, invalid sequence.
- **Structure:** field thiếu/thừa, duplicate key, nesting sâu, array rỗng/lớn.
- **Type:** string thay số, boolean thay object, null thay required field.
- **Ordering:** đổi thứ tự field/message, duplicate hoặc reorder event.
- **Numeric:** âm, zero, max/min, overflow boundary, exponent và precision.
- **Path/identifier:** separator, case, percent-encoding, reserved character.
- **Compression/archive:** entry count, metadata, truncated stream, ratio boundary.
- **State:** token expiry, duplicate operation, retry, disconnect và reconnect.

Không chỉ fuzz các input hoàn toàn ngẫu nhiên. Input gần hợp lệ thường đi sâu hơn vào logic ứng dụng và tạo finding có giá trị.

## 12. Test oracle và hành vi cần phát hiện

Fuzzer cần biết điều gì là bất thường. Không có oracle, một campaign có thể chạy lâu nhưng chỉ thu thập output khó diễn giải.

Oracle phổ biến:

- Process crash hoặc unexpected termination.
- Memory sanitizer: out-of-bounds, use-after-free, double-free, undefined behavior.
- Unhandled exception hoặc panic không được phép.
- Timeout hoặc resource consumption vượt budget.
- Vi phạm invariant/business rule.
- Parser chấp nhận input ngoài schema hoặc từ chối input hợp lệ.
- Hai implementation diễn giải cùng input khác nhau ở security-relevant field.
- Side effect không được phép hoặc trạng thái bị thay đổi một phần.
- Authorization/tenant isolation invariant bị vi phạm.
- Audit event bị thiếu hoặc ghi sai actor/outcome.

HTTP 500 có thể là dấu hiệu cần điều tra nhưng không phải mọi 500 đều là vulnerability. Một HTTP 400 có thể là hành vi đúng nếu input sai. Oracle cần phân biệt rejection an toàn với crash, leakage hoặc state corruption.

## 13. Memory safety và runtime instrumentation

Với code native, sanitizer và runtime instrumentation giúp phát hiện lỗi khó thấy.

Các loại tín hiệu:

- AddressSanitizer: một số lỗi truy cập bộ nhớ ngoài giới hạn, use-after-free.
- UndefinedBehaviorSanitizer: một số hành vi undefined trong C/C++.
- MemorySanitizer: một số trường hợp đọc uninitialized memory.
- ThreadSanitizer: data race trong cấu hình và workload phù hợp.
- Leak sanitizer/profiler: memory leak hoặc resource growth.
- Runtime assertion và invariant checker.

Chọn instrumentation phù hợp với target và toolchain. Sanitizer build có thể chậm hơn production build và không đại diện đầy đủ cho mọi hành vi runtime; dùng nó để tìm lỗi, sau đó xác minh trong cấu hình build phù hợp.

## 14. Resource exhaustion và denial of service

Input có thể làm parser hoặc service tiêu thụ tài nguyên bất thường dù không gây crash.

Kiểm tra:

- Payload size và decompressed size.
- Nesting depth, object count, field count và alias expansion.
- CPU time và memory allocation.
- Regex/backtracking và algorithmic complexity.
- Queue backlog, retry storm và concurrency.
- Connection/session exhaustion.
- File descriptor, thread, socket và temporary storage.
- Timeout propagation và cancellation.

Đặt budget rõ ràng cho mỗi iteration. Dừng campaign nếu target vượt ngưỡng đã thỏa thuận. Không dùng payload lớn hoặc concurrency cực đoan trên production để “thử xem có sập không”.

## 15. Fuzzing API và web input

Với HTTP/API, fuzz từng lớp input và quan sát cách các thành phần diễn giải.

### 15.1. Request components

- Path segment và path normalization.
- Query parameter, duplicate parameter và parameter order.
- Header name/value, duplicate header và case handling.
- Cookie và session encoding.
- JSON/XML/form/multipart body.
- Content-Type, Content-Length và transfer framing.
- Method, version và route fallback.
- Unicode, percent-encoding và canonicalization.

### 15.2. Security-relevant oracle

- Gateway và backend có cùng cách xác định route không?
- Authorization có được áp dụng cho đúng canonical resource không?
- Duplicate parameter có làm bypass policy hoặc thay đổi giá trị được xác thực không?
- Request bị từ chối có tạo side effect không?
- Parser error có làm lộ stack trace hoặc secret không?
- Rate limit và request size limit có được enforce nhất quán không?

Fuzzing HTTP cần dùng test gateway/backend và account giả. Không tạo request volume cao tới hệ thống không được cấp phép.

## 16. Fuzzing file, document và archive parser

File parser thường có input space lớn, nhiều metadata và dependency native.

Target ví dụ:

- Image decoder và thumbnail generator.
- PDF/document previewer.
- XML/JSON/YAML import.
- ZIP/TAR/archive extraction.
- Audio/video codec.
- Font, metadata và binary resource parser.
- Backup/restore reader.

Test dimensions:

- File rỗng, truncated hoặc có magic bytes không khớp extension.
- Header/length/checksum không nhất quán.
- Metadata lặp, thiếu hoặc sai type.
- Nested object/archive và entry count lớn.
- Compression ratio và decompressed size.
- Path entry và tên file bất thường trong sandbox.
- Version/feature không được hỗ trợ.
- Parser output không nhất quán giữa các library/version.

File fuzzing nên chạy trong sandbox với filesystem giả, quyền non-root, không có secret và network egress bị chặn. Không giải nén hoặc mở file fuzz vào thư mục production/shared.

## 17. Fuzzing protocol và state machine

Protocol fuzzing cần kiểm tra cả framing và trình tự tương tác.

Các dimension:

- Length prefix, delimiter và frame boundary.
- Fragmentation, coalescing và partial message.
- Version negotiation và unsupported feature.
- State transition không hợp lệ.
- Duplicate, replay, reorder và out-of-sequence message.
- Disconnect/reconnect và timeout.
- Authentication trước/sau message.
- Concurrent request và cancellation.

Với protocol có state, harness cần reset session hoặc tạo session mới giữa test case để tránh state leakage. Khi fuzz sequence, lưu toàn bộ sequence và state setup để tái hiện.

## 18. Differential fuzzing tại trust boundary

Một attack path có thể đi qua nhiều parser hoặc normalization layer. Cùng một input có thể được hiểu khác nhau bởi CDN, WAF, API gateway, framework và backend.

Thiết kế differential test:

1. Chọn hai implementation/layer cần so sánh.
2. Định nghĩa output semantic cần tương đương, không chỉ byte-for-byte.
3. Tạo input hợp lệ và gần hợp lệ.
4. Gửi input trong test environment.
5. So sánh route, identity, parsed field, authorization decision và side effect.
6. Phân loại khác biệt: expected normalization, compatibility issue hay security boundary mismatch.

Không giả định mọi khác biệt là lỗ hổng. Tập trung vào khác biệt có thể làm gateway cho qua nhưng backend diễn giải thành resource/action khác, hoặc ngược lại.

## 19. Fuzzing authorization và tenant isolation

Fuzzing không chỉ kiểm tra parser. Có thể sinh tổ hợp principal, role, tenant, object ID, action và state để kiểm tra invariant.

Ví dụ invariant:

- User tenant A không thể đọc hoặc sửa object tenant B.
- Read-only role không thể thực hiện write/delete/export.
- Token hết hạn hoặc sai audience không được chấp nhận.
- Resource bị revoke không tiếp tục truy cập qua cache stale ngoài policy.
- Request bị deny không tạo side effect.
- Retry cùng idempotency key không tạo giao dịch trùng.

Dùng tenant/user giả và fixture có owner rõ. Không fuzz bằng cách thay ID trên dữ liệu khách hàng thật hoặc tạo thao tác thanh toán/ủy quyền thật.

## 20. Coverage và hiệu quả campaign

Coverage giúp đánh giá fuzzer có đi sâu vào target hay không.

Các metric:

- Function/line/branch coverage phù hợp với target.
- Unique paths hoặc coverage edges.
- Input executions per second.
- Corpus size và corpus growth.
- Unique crash/sanitizer finding.
- Timeout/hang rate.
- Resource usage và campaign stability.
- Thời gian từ finding đến reproducer và fix.
- Tỷ lệ finding trở thành regression test.

Không tối ưu chỉ executions per second. Fuzzer chạy rất nhanh nhưng không đi qua validation hoặc không có oracle có thể kém hiệu quả. Coverage tăng cũng không đồng nghĩa giảm risk; cần map target và finding về attack surface/asset.

## 21. Campaign design và thời lượng

Một campaign có mục tiêu, cấu hình và tiêu chí kết thúc rõ ràng.

Campaign record nên có:

- Target/build/version/commit.
- Harness và fuzzer/tool version.
- Seed corpus hash/version.
- Mutation/generation configuration.
- Sanitizer/runtime flags.
- CPU/memory/worker quota.
- Start/end time và duration.
- Environment và network scope.
- Coverage snapshot.
- Crash/hang count và finding IDs.
- Người chịu trách nhiệm và trạng thái triage.

Chạy smoke fuzz trong pull request hoặc nightly; campaign dài hơn theo lịch hoặc trước release cho parser quan trọng. Với mỗi target, chọn thời lượng dựa trên risk, throughput và ngân sách. Không dùng “đã chạy 24 giờ” làm bằng chứng tuyệt đối rằng target an toàn.

## 22. Triage finding

Fuzzing có thể tạo nhiều artifact tương tự hoặc lỗi không ổn định. Triage giúp phân biệt bug thật, duplicate, harness defect và expected rejection.

Quy trình:

1. Lưu input gây lỗi, command, build ID, seed và environment.
2. Re-run input trên target/harness cùng version.
3. Xác định crash, sanitizer, timeout, invariant hoặc differential mismatch.
4. Kiểm tra harness có reset state và oracle có đúng không.
5. Minimize input để bỏ phần không cần thiết.
6. Nhóm duplicate theo stack trace, root cause và code location.
7. Xác định reachability từ entry point và attacker control.
8. Xác định process privilege, asset và impact.
9. Đánh giá reproducibility và confidence.
10. Tạo finding với owner, severity, evidence và remediation.

Không xếp mọi crash cùng mức nghiêm trọng. Crash trong test-only utility khác với memory corruption trong parser public chạy bằng identity có quyền rộng. Ngược lại, crash DoS trên public endpoint vẫn có thể có impact cao.

## 23. Reproduction và minimization

Một finding có giá trị cần có reproducer nhỏ, ổn định và không chứa dữ liệu nhạy cảm.

Thông tin tái hiện:

- Input hoặc sequence tối thiểu.
- Target version/commit và build flags.
- Harness/fuzzer version.
- Environment và dependency.
- Lệnh chạy test an toàn.
- Expected behavior và observed behavior.
- Stack trace/sanitizer report đã redact phù hợp.
- Reproduction rate và điều kiện phụ thuộc.

Minimization có thể loại byte, field, node hoặc message mà vẫn giữ failure. Giữ bản gốc ở kho evidence theo policy; không thay thế bằng minimized sample nếu cần bảo toàn forensic.

## 24. Severity và attack-path context

Severity của fuzz finding cần được đánh giá theo khả năng attacker đưa input đến target và hậu quả của lỗi.

Yếu tố:

- Entry point public, partner, internal hay privileged.
- Authentication/authorization requirement.
- Attacker kiểm soát được toàn bộ input hay chỉ một phần.
- Parser chạy với quyền và network access nào.
- Asset downstream có thể đọc, sửa hoặc làm gián đoạn.
- Crash có thể lặp lại từ xa hay chỉ cần file local.
- Memory corruption có thể ảnh hưởng confidentiality/integrity/execution không.
- Có sandbox, resource limit, rate limit và monitoring không.
- Số service dùng chung parser/library.
- Exploitability, confidence và điều kiện khai thác.

Ghi impact, likelihood, exploitability và confidence riêng. Không suy luận remote code execution chỉ từ một sanitizer report; cũng không hạ thấp DoS nếu attacker có thể kích hoạt từ public endpoint với chi phí thấp.

## 25. Remediation và regression corpus

Khi sửa lỗi, xử lý nguyên nhân gốc thay vì chỉ thêm một check cục bộ cho input đã tìm thấy.

Remediation có thể gồm:

- Validate schema/type/range trước khi xử lý.
- Sửa parser bounds, ownership, lifetime và error handling.
- Thay thư viện lỗi thời hoặc cấu hình parser an toàn.
- Giới hạn size, depth, decompression ratio và timeout.
- Chuẩn hóa input nhất quán giữa proxy/gateway/backend.
- Enforce authorization và tenant scope tại server/data layer.
- Tách parser khỏi secret và giảm process privilege.
- Thêm rate limit, quota, circuit breaker và monitoring.

Sau khi sửa:

1. Thêm minimized reproducer vào regression corpus.
2. Tạo deterministic test cho root cause.
3. Chạy target với sanitizer và fuzz campaign ngắn.
4. Kiểm tra behavior hợp lệ không bị phá vỡ.
5. Kiểm tra các version/consumer dùng chung parser.
6. Xác minh alert/log và resource limit.
7. Ghi finding closure evidence và residual risk.

Regression corpus cần được review và không chứa secret, PII hoặc file độc quyền ngoài phạm vi lưu trữ được phép.

## 26. Tích hợp fuzzing vào CI/CD

Không phải campaign nào cũng phù hợp chạy trong mỗi pull request.

| Giai đoạn | Kiểm thử | Mục tiêu |
|---|---|---|
| Pull request | Unit/property tests và smoke fuzz ngắn | Phát hiện regression nhanh |
| Merge/main | Corpus replay và sanitizer test | Bảo vệ nhánh chính |
| Nightly | Coverage-guided campaign có quota | Khám phá input mới |
| Pre-release | Targeted campaign cho parser/API quan trọng | Đánh giá rủi ro release |
| Dependency update | Replay corpus và differential test | Phát hiện behavior drift |
| Incident fix | Regression reproducer và retest | Ngăn lỗi tái xuất hiện |

Pipeline cần:

- Pin fuzzer/toolchain version.
- Lưu corpus và crash artifact có access control.
- Giới hạn CPU, memory, duration và parallelism.
- Phân biệt expected timeout với finding.
- Không cho PR untrusted truy cập secret hoặc production credential.
- Cô lập runner và chặn egress ngoài scope.
- Có owner triage và SLA cho finding.
- Không tự động publish artifact chứa input nhạy cảm.

## 27. Ví dụ: fuzz parser JSON của API import

Một service nhận JSON import qua API, validate schema rồi gửi message cho worker. Worker chạy với quyền đọc object storage và ghi database tenant.

Test plan:

1. Tạo schema fixture cho các loại import hợp lệ.
2. Sinh input có field thiếu/thừa, duplicate key, sai type, nested array, Unicode và numeric boundary.
3. Giới hạn payload bytes, nesting depth và item count.
4. Dùng test tenant, test bucket và database sandbox.
5. Kiểm tra parser không crash, timeout hoặc tạo memory growth bất thường.
6. Kiểm tra schema reject không gửi message và không tạo side effect.
7. Kiểm tra tenant ID được lấy từ server-side context, không tin field do client gửi.
8. Kiểm tra lỗi trả reason code an toàn và audit event ghi outcome.
9. Lưu mọi input làm crash hoặc vi phạm invariant.
10. Minimize input, sửa parser/validation và thêm regression test.

Oracle chính:

- Input hợp lệ được xử lý theo schema.
- Input không hợp lệ bị từ chối có kiểm soát.
- Không có message hoặc database write khi validation thất bại.
- Không thể đọc/ghi tenant khác.
- CPU/memory/time nằm trong budget.
- Audit event có actor, tenant, outcome và request reference; không log raw payload.

## 28. Ví dụ: property-based test cho tenant boundary

Một property có thể kiểm tra rằng mọi object được trả về đều thuộc tenant của principal đã xác minh.

~~~python
from hypothesis import given, strategies as st

@given(
    caller_tenant=st.uuids(),
    object_tenant=st.uuids(),
    object_id=st.uuids(),
)
def test_read_never_crosses_tenant(caller_tenant, object_tenant, object_id):
    principal = test_principal(tenant_id=caller_tenant)
    resource = test_object(id=object_id, tenant_id=object_tenant)

    result = read_object(principal, resource.id)

    if caller_tenant != object_tenant:
        assert result.is_denied_or_not_found()
    else:
        assert result.is_allowed()
        assert result.object.tenant_id == caller_tenant
~~~

Đây là ví dụ minh họa; `test_principal`, `test_object` và `read_object` phải dùng fixture cô lập. Test cần kiểm tra cả side effect, cache và repository layer, không chỉ response HTTP. Nếu API cố ý che existence bằng 404, oracle phải chấp nhận semantics đó.

## 29. Những lỗi thường gặp khi triển khai fuzzing

- **Harness che exception:** bắt mọi lỗi rồi trả success khiến oracle mất tín hiệu.
- **State không reset:** input trước ảnh hưởng input sau, tạo flaky result.
- **Chỉ dùng input random:** parser từ chối quá sớm, không đi sâu vào business logic.
- **Seed không đại diện:** corpus thiếu format/version/state quan trọng.
- **Không có oracle:** chỉ đếm request mà không kiểm tra invariant hoặc side effect.
- **Không giới hạn resource:** fuzz campaign làm cạn runner hoặc service.
- **Fuzz target không đúng boundary:** test parser trực tiếp nhưng bỏ qua normalization/auth layer cần đánh giá.
- **Không lưu reproducer:** finding không thể xác minh hoặc regression.
- **Không triage duplicate:** nhiều crash cùng root cause bị đếm thành nhiều finding.
- **Đánh đồng coverage với security:** coverage cao không chứng minh absence of vulnerability.
- **Không có owner:** crash artifact tích tụ nhưng không được sửa.
- **Đưa dữ liệu thật vào corpus:** tạo thêm kho chứa PII/secret và rủi ro rò rỉ.
- **Fuzz production không giới hạn:** có thể gây gián đoạn và side effect thật.

## 30. Checklist input fuzz testing

- [ ] Target, owner, build/version và environment đã được xác định chưa?
- [ ] Scope, permission, rate, concurrency, time và stop condition đã được duyệt chưa?
- [ ] Input surface và trust boundary đã được inventory chưa?
- [ ] Đã phân loại parser, protocol, API, file, message và configuration input chưa?
- [ ] Harness reset state, cô lập dependency và có thể tái hiện không?
- [ ] Seed corpus có input hợp lệ, boundary và regression case không?
- [ ] Mutation/generation strategy phù hợp với cấu trúc target không?
- [ ] Oracle phát hiện crash, sanitizer, timeout, invariant và side effect không?
- [ ] Resource limit cho input, CPU, memory, time và concurrency đã có chưa?
- [ ] Fuzz runner có non-secret test identity, synthetic data và egress restriction không?
- [ ] Campaign có coverage, execution, crash, timeout và corpus metric không?
- [ ] Crash artifact có build ID, command, seed và environment để tái hiện không?
- [ ] Finding được minimize, deduplicate, đánh giá attack-path context và gán owner chưa?
- [ ] Root cause đã được sửa và regression corpus được cập nhật chưa?
- [ ] CI/CD phân biệt smoke fuzz, nightly và pre-release campaign chưa?
- [ ] Artifact/corpus được bảo vệ khỏi PII, secret và truy cập trái phép chưa?
- [ ] Có incident/stop procedure khi target gây tải hoặc phát hiện side effect không?

## Kết luận

Input fuzz testing giúp khám phá cách ứng dụng xử lý dữ liệu ngoài dự kiến trên các entry point, parser và trust boundary. Hiệu quả phụ thuộc vào việc chọn target theo rủi ro, tạo harness và oracle đáng tin, kết hợp seed hợp lệ với mutation/generation, giới hạn tài nguyên và giữ môi trường kiểm thử an toàn. Mỗi finding cần được tái hiện, tối thiểu hóa, gắn với asset và attack path, sửa nguyên nhân gốc rồi đưa vào regression corpus. Khi tích hợp smoke fuzz, nightly campaign và pre-release testing vào CI/CD, tổ chức có thể phát hiện sớm lỗi input handling và giảm khả năng lỗi cũ quay lại.
