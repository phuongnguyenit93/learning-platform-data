# Unsafe deserialization

## Mục tiêu bài học

Sau bài này, bạn có thể nhận diện các luồng dữ liệu được deserialize từ nguồn không đáng tin cậy; giải thích vì sao việc khôi phục object graph có thể kích hoạt hành vi ngoài dự kiến; phân tích gadget chain, type confusion và rủi ro theo runtime/framework; phân biệt deserialization với parsing dữ liệu thông thường; đồng thời thiết kế format/schema an toàn, allowlist type, giới hạn tài nguyên và kiểm soát trust boundary. Bạn cũng sẽ biết cách kiểm kê entry point, đánh giá impact, kiểm thử trong môi trường được phê duyệt, giám sát dependency và xử lý dữ liệu serialized bị nghi ngờ.

## 1. Serialization và deserialization là gì?

**Serialization** chuyển một cấu trúc dữ liệu hoặc object trong bộ nhớ thành dạng có thể lưu trữ hoặc truyền đi, chẳng hạn JSON, XML, YAML, binary protocol hoặc định dạng object native của một ngôn ngữ.

**Deserialization** đọc dữ liệu đã serialized và tái tạo cấu trúc dữ liệu hoặc object trong bộ nhớ. Tùy định dạng và thư viện, quá trình này có thể chỉ tạo map/list/primitive hoặc khởi tạo class, khôi phục reference, gọi constructor, setter, callback hay hook của object.

Ví dụ luồng thông thường:

```text
Application object
  -> serialize
  -> bytes/text
  -> network, file, queue or cache
  -> deserialize
  -> application data/object
```

Serialization hữu ích cho API, session, cache, message queue, file import/export, RPC, persistence và inter-service communication. Rủi ro phát sinh khi hệ thống coi dữ liệu serialized là đáng tin chỉ vì nó có định dạng hợp lệ hoặc đến từ một thành phần nội bộ.

Điểm quan trọng là deserialization có thể là một điểm thực thi logic. Với một số định dạng object native, dữ liệu có thể yêu cầu runtime tạo instance của class và phục hồi object graph. Nếu class hoặc dependency có hook nguy hiểm, quá trình này có thể dẫn đến file access, network access, command execution, thay đổi trạng thái hoặc lỗi tài nguyên.

## 2. Unsafe deserialization là gì?

**Unsafe deserialization** xảy ra khi ứng dụng tái tạo object hoặc cấu trúc dữ liệu từ input không đáng tin cậy mà không giới hạn type, schema, kích thước, độ sâu, reference hoặc hành vi được phép.

Các điều kiện rủi ro thường gồm:

- Dữ liệu do client, partner hoặc người dùng kiểm soát được đưa vào native object deserializer.
- Runtime cho phép khởi tạo class tùy ý hoặc khôi phục object graph phức tạp.
- Class trên classpath có constructor, callback, setter hoặc magic method tạo side effect.
- Ứng dụng tin dữ liệu serialized chỉ vì nó đến từ cache, queue hoặc internal network.
- Không xác minh producer, integrity, version hoặc schema.
- Parser không giới hạn kích thước, độ sâu, số object, alias hoặc thời gian xử lý.
- Sau khi deserialize, ứng dụng tự động bind object vào domain model có quyền cao.

Hậu quả có thể là remote code execution, file write/read, SSRF, privilege escalation, authentication bypass, data tampering, denial of service hoặc lỗi logic. Không phải mọi unsafe deserialization đều dẫn đến RCE; impact phụ thuộc định dạng, runtime, gadget có sẵn, quyền của process và đường đi đến asset.

## 3. Vì sao deserialization là trust boundary?

Một byte stream không mang theo bằng chứng rằng object được tạo bởi code đáng tin, vẫn đúng phiên bản hoặc thuộc schema mà receiver mong đợi. Dữ liệu có thể bị sửa, replay, thay nguồn, cắt ghép hoặc tạo mới hoàn toàn.

Các nguồn không nên tự động được tin:

- HTTP body, cookie, query parameter và file upload.
- Mobile/browser client và local storage.
- Webhook hoặc API của partner.
- Queue/topic, event bus và dead-letter queue.
- Cache, session store và distributed state.
- File backup/import/export.
- Database field hoặc blob được ghi bởi service khác.
- CI artifact, plugin package và serialized build metadata.
- Internal RPC hoặc service-to-service message.

“Internal” mô tả vị trí mạng hoặc quyền sở hữu, không chứng minh dữ liệu không thể bị attacker kiểm soát. Một attacker có thể ghi dữ liệu vào queue qua producer bị xâm nhập, sửa cache qua credential lộ hoặc đưa payload qua API trước khi dữ liệu đến worker nội bộ.

## 4. Phân biệt parsing dữ liệu với khôi phục object

Không phải mọi thao tác đọc JSON/XML/YAML đều giống nhau về rủi ro. Cần hiểu deserializer đang tạo ra loại dữ liệu nào và có thể kích hoạt hành vi gì.

| Cách xử lý | Kết quả thường thấy | Rủi ro cần xem xét |
|---|---|---|
| Parse JSON thành primitive/map/list | Dữ liệu có cấu trúc đơn giản | Schema, type, size, depth, duplicate key |
| Parse XML/YAML | Tree hoặc mapping | Entity expansion, alias/resource exhaustion, tag/type handling |
| Deserialize native object format | Object graph/class instance | Type instantiation, gadget chain, callbacks, magic methods |
| Bind request trực tiếp vào domain object | Object nghiệp vụ có thể có quyền/behavior | Mass assignment, setter side effect, invariant bypass |
| Decode signed/encrypted blob | Dữ liệu sau xác minh hoặc giải mã | Key trust, replay, version, authorization và parser safety |

Chọn parser an toàn không loại bỏ mọi rủi ro. JSON vẫn có thể gây mass assignment, parser DoS hoặc validation bypass nếu schema lỏng. XML vẫn có thể bị XXE nếu entity processing không được tắt. Cần đánh giá cả format, parser, binding và xử lý sau parse.

## 5. Object graph và gadget chain

Object graph là tập các object và reference được khôi phục từ dữ liệu serialized. Một số runtime hỗ trợ polymorphic type, reference sharing, cyclic reference hoặc class metadata.

**Gadget** là một class hoặc chuỗi hành vi có sẵn trong ứng dụng/dependency mà khi được kích hoạt theo cách nhất định có thể tạo side effect. **Gadget chain** kết hợp nhiều hành vi thành đường thực thi có tác động.

Một chain có thể liên quan đến:

- Constructor, deserialization callback hoặc lifecycle hook.
- Getter/setter hoặc property access có side effect.
- Magic method như `__wakeup`, `__destruct`, `__toString` trong một số runtime.
- Java serialization callbacks như `readObject` hoặc `readResolve`.
- .NET serialization callbacks hoặc type converters.
- Framework component thực hiện lookup, file access, expression evaluation hoặc network call.
- Dependency được load gián tiếp nhưng không được ứng dụng gọi trực tiếp.

Không cần class có tên nguy hiểm. Một class hợp lệ trong thư viện có thể trở thành gadget khi được kết hợp với object khác và dữ liệu đầu vào phù hợp. Vì vậy, inventory dependency và loại bỏ native deserialization từ nguồn không tin cậy quan trọng hơn việc chỉ tìm một class cụ thể.

## 6. Tác động có thể xảy ra

Impact phụ thuộc runtime, quyền process, network access và asset mà ứng dụng có thể chạm tới.

- **Remote code execution:** thực thi logic hoặc command trong process deserialize nếu gadget chain và điều kiện runtime cho phép.
- **File access:** đọc, ghi hoặc xóa file trong phạm vi quyền của process.
- **SSRF/network pivot:** tạo request đến internal service, metadata endpoint hoặc third-party endpoint.
- **Privilege escalation:** lạm dụng service identity hoặc quyền của process để truy cập asset cao hơn.
- **Authentication/session bypass:** giả mạo hoặc thay đổi object session, principal hay state nếu trust model yếu.
- **Data integrity:** sửa object, role, owner, payment state hoặc business record.
- **Denial of service:** payload lớn, nested graph, recursion, alias expansion, memory/CPU exhaustion.
- **Information disclosure:** lỗi parser, exception hoặc debug output làm lộ path, class, config và secret metadata.

Không suy luận RCE chỉ từ việc ứng dụng dùng `deserialize`. Cần xác định format, type behavior, classpath, hook, quyền process và khả năng reachability. Tuy nhiên, việc chưa chứng minh RCE không có nghĩa rủi ro thấp nếu parser vẫn cho phép object type tùy ý hoặc resource exhaustion.

## 7. Các nguồn serialized input cần inventory

Lập inventory theo entry point và luồng dữ liệu:

| Nguồn | Ví dụ | Câu hỏi cần kiểm tra |
|---|---|---|
| HTTP/API | Request body, cookie, token blob | Client có thể kiểm soát bytes hoặc type nào? |
| Session | Serialized server-side session | Ai ghi session store, có integrity và version không? |
| Cache | Object cache, distributed cache | Service nào có quyền ghi key/value? |
| Queue/event | Binary message, event payload | Producer identity và schema được xác minh thế nào? |
| File | Import, backup, project file | File có thể đến từ user/partner không? |
| RPC | Native object hoặc binary protocol | Có auth, type registry và schema version không? |
| Database | Blob, serialized column | Service nào ghi và migration có kiểm soát không? |
| Plugin/config | Plugin state, framework config | Có thể load class hoặc module từ input không? |
| CI/CD | Build metadata, artifact manifest | Artifact provenance và producer trust được xác minh không? |

Ghi route, consumer, parser, format, library/version, source identity, trust boundary, output object type, side effect và owner. Tìm cả code path gián tiếp qua framework, middleware, ORM, cache client và message consumer.

## 8. Ngôn ngữ và định dạng thường gặp

Các runtime có cơ chế serialization riêng và mức nguy hiểm khác nhau. Không giả định mọi implementation có cùng hành vi; kiểm tra tài liệu/version thực tế.

### 8.1. Java native serialization

Java native serialization có thể khôi phục object graph và gọi callback như `readObject` hoặc `readResolve`. Nếu dữ liệu đến từ nguồn không tin cậy và classpath có gadget chain phù hợp, deserialization có thể gây side effect nghiêm trọng.

Khuyến nghị:

- Tránh dùng Java native serialization cho dữ liệu do client/partner kiểm soát.
- Ưu tiên DTO/schema rõ ràng với JSON hoặc protocol có type registry giới hạn.
- Nếu phải đọc object stream cũ, dùng `ObjectInputFilter`/filter tương ứng để allowlist class cần thiết và giới hạn depth, reference, array length và stream size.
- Không dựa vào blocklist vài class; dependency mới có thể thêm gadget khác.
- Không deserialize trước rồi mới kiểm tra object type.
- Theo dõi thư viện có callback hoặc behavior nhạy cảm.

### 8.2. .NET và BinaryFormatter

`BinaryFormatter` là cơ chế legacy có rủi ro cao khi xử lý dữ liệu không đáng tin cậy và đã bị Microsoft đánh dấu không an toàn/obsolete trong các nền tảng hiện đại. Không dùng nó cho dữ liệu bên ngoài. Chuyển sang serializer có schema/DTO rõ ràng như `System.Text.Json` hoặc protocol phù hợp, với type polymorphism được giới hạn.

Nếu còn dữ liệu legacy, lập kế hoạch migration và cô lập decoder cũ. Không bật lại formatter unsafe chỉ để tương thích mà không có đánh giá rủi ro, owner và thời hạn loại bỏ.

### 8.3. PHP serialization

PHP `unserialize()` có thể khôi phục object và kích hoạt magic methods như `__wakeup` hoặc `__destruct`. Dữ liệu không tin cậy có thể gây object injection khi class phù hợp có mặt.

Ưu tiên JSON hoặc format dữ liệu thuần. Nếu phải xử lý dữ liệu legacy, không cho phép class tùy ý; sử dụng giới hạn class theo khả năng runtime, kiểm tra phiên bản và không coi `allowed_classes` là thay thế cho schema, validation và integrity. Không deserialize input từ cookie/client chỉ vì nó được mã hóa Base64.

### 8.4. Python pickle

`pickle` có khả năng tái tạo object và có thể gọi callable trong quá trình unpickle. Không dùng `pickle.loads()` trên dữ liệu đến từ client, file upload, partner hoặc nguồn có thể bị sửa. HMAC/chữ ký có thể bảo vệ integrity nếu key và producer trust được quản lý đúng, nhưng không biến pickle thành format an toàn cho nguồn không đáng tin và không chống replay nếu thiếu nonce/version.

Với dữ liệu trao đổi, ưu tiên JSON/MessagePack/protobuf hoặc schema phù hợp, rồi validate thành DTO/primitive. Không dùng pickle cho cache/queue dùng chung nếu nhiều principal có thể ghi dữ liệu vào đó.

### 8.5. Ruby Marshal

Ruby `Marshal.load` có thể khôi phục object và kích hoạt behavior của class. Không load Marshal data từ nguồn không đáng tin. Dùng JSON hoặc schema định nghĩa rõ; nếu cần migration legacy, cô lập decoder và chuyển dữ liệu sang format mới.

### 8.6. YAML

Một số YAML loader hỗ trợ custom tag và object construction. Safe loader hạn chế loại object có thể tạo nhưng behavior khác nhau theo thư viện/version. Dùng safe mode, allowlist tag tối thiểu, giới hạn alias/depth/size và validate schema. Không bật arbitrary object construction chỉ để thuận tiện cấu hình.

### 8.7. XML

XML parser có rủi ro liên quan entity và external resource. XXE không đồng nghĩa với native object deserialization nhưng thường xuất hiện trong cùng nhóm xử lý dữ liệu phức tạp. Tắt external entity/DTD nếu không cần; giới hạn entity expansion và kích thước; không cho parser truy cập file hoặc network ngoài scope.

## 9. Gadget chain và dependency inventory

Đánh giá gadget chain cần biết classpath hoặc package set ở runtime, không chỉ source code trực tiếp.

Kiểm tra:

- Framework và thư viện serialization/parser.
- Dependency transitively loaded.
- Class có callback, magic method, converter hoặc reflection behavior.
- Plugin, extension và custom type registration.
- Phiên bản thư viện có advisory liên quan deserialization.
- Runtime classpath khác nhau giữa build, test và production.
- Dependency nào được load theo request hoặc configuration.

SBOM và dependency graph hỗ trợ inventory nhưng không chứng minh gadget có thể khai thác. Cần kết hợp version, reachable code path, parser behavior và runtime permissions. Gỡ dependency không cần thiết và nâng cấp thư viện giúp giảm gadget availability.

## 10. Type confusion và polymorphic deserialization

Polymorphic deserialization cho phép payload chỉ định subtype hoặc class cụ thể. Nếu allowlist quá rộng, attacker có thể chọn type có behavior ngoài dự kiến.

Rủi ro:

- Type discriminator được client kiểm soát.
- Auto-type/default typing bật cho mọi class.
- Base type có nhiều subtype không cùng trust level.
- Domain model được deserialize trực tiếp và chứa method có side effect.
- Type name được resolve qua reflection hoặc class loader.
- Version mismatch khiến field mới được diễn giải sai.

Biện pháp:

- Dùng DTO/schema cụ thể cho từng endpoint hoặc message type.
- Tắt auto-type hoặc polymorphic feature nếu không cần.
- Nếu cần polymorphism, allowlist subtype rõ ràng theo use case.
- Không resolve class từ tên do input tự do cung cấp.
- Validate discriminator và version trước khi bind domain object.
- Tách transport model khỏi domain model.

## 11. Validation sau deserialize không đủ

Một sai lầm phổ biến là deserialize object tùy ý rồi mới kiểm tra field. Nếu object construction đã kích hoạt callback hoặc side effect, validation xảy ra quá muộn.

Thứ tự an toàn:

1. Giới hạn raw input size và encoding.
2. Xác minh producer/integrity khi protocol yêu cầu.
3. Parse bằng parser an toàn và type/schema bị giới hạn.
4. Kiểm tra cấu trúc, field, version, depth và cardinality.
5. Map sang DTO/command chỉ chứa dữ liệu cần thiết.
6. Validate business invariant và authorization.
7. Thực hiện side effect sau khi mọi kiểm tra cần thiết hoàn tất.

Với native object deserializer không thể bảo đảm bước 3 an toàn cho untrusted data, cần thay format hoặc cô lập decoder. Không coi validation domain sau đó là biện pháp ngăn gadget chain.

## 12. Safe format và schema-first design

Với dữ liệu trao đổi, ưu tiên format chỉ biểu diễn primitive, collection và field đã định nghĩa, thay vì object graph có thể khôi phục class tùy ý.

Ví dụ lựa chọn:

- JSON với JSON Schema hoặc DTO cụ thể.
- Protocol Buffers với schema và type registry được quản lý.
- Avro với schema registry và compatibility policy.
- MessagePack với mapping sang kiểu dữ liệu giới hạn.
- CBOR với profile/tag allowlist phù hợp.

Format an toàn vẫn cần:

- Schema validation và versioning.
- Giới hạn input size, depth, field count và string length.
- Kiểm soát duplicate key và canonicalization.
- Unknown field policy rõ ràng.
- Numeric range và enum validation.
- Authorization trên object/resource sau khi parse.
- Kiểm soát replay, authenticity và producer identity.

Không đưa toàn bộ domain object vào wire format. Dùng DTO/command riêng, chỉ chứa field mà caller được phép cung cấp.

## 13. Ví dụ: dùng JSON DTO thay cho pickle

Mẫu không an toàn:

```python
import pickle

def load_job(raw: bytes):
    # Do not use this with untrusted input.
    return pickle.loads(raw)
```

Mẫu an toàn hơn cho dữ liệu thuần:

```python
import json

ALLOWED_FIELDS = {"job_id", "operation", "resource_id"}
ALLOWED_OPERATIONS = {"preview", "reindex"}

def parse_job(raw: bytes):
    if len(raw) > 64 * 1024:
        raise ValueError("payload too large")

    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("object expected")
    if set(value) - ALLOWED_FIELDS:
        raise ValueError("unknown field")
    if value.get("operation") not in ALLOWED_OPERATIONS:
        raise ValueError("unsupported operation")
    if not isinstance(value.get("job_id"), str):
        raise ValueError("invalid job_id")
    if not isinstance(value.get("resource_id"), str):
        raise ValueError("invalid resource_id")

    return JobCommand(
        job_id=value["job_id"],
        operation=value["operation"],
        resource_id=value["resource_id"],
    )
```

Đây là ví dụ minh họa, chưa thay thế authorization, canonicalization, duplicate-key policy, JSON parser limits hoặc validation đầy đủ cho domain. `JobCommand` nên là DTO dữ liệu thuần; server vẫn phải xác minh principal có quyền trên resource trước khi xử lý job.

## 14. Integrity, signature và authenticity

Một số hệ thống ký hoặc MAC dữ liệu serialized để phát hiện sửa đổi. Đây là lớp bảo vệ hữu ích nhưng không làm mọi payload trở nên an toàn.

Kiểm tra:

- Ai ký và identity đó được tin cậy vì lý do gì?
- Key có được bảo vệ, rotate và revoke không?
- Signature/MAC bao phủ toàn bộ bytes hoặc canonical representation nào?
- Có kiểm tra algorithm và key ID theo allowlist không?
- Có ràng buộc audience, purpose, tenant và version không?
- Có nonce, timestamp hoặc sequence để chống replay không?
- Payload được deserialize bằng parser an toàn sau khi xác minh không?

Chữ ký hợp lệ chứng minh dữ liệu được tạo bởi holder của key và chưa bị thay đổi theo phạm vi ký. Nó không chứng minh producer không bị compromise, payload không độc hại, quyền vẫn còn hợp lệ hoặc dữ liệu chưa bị replay. Một signed pickle vẫn có thể nguy hiểm nếu signer bị chiếm hoặc ký nhầm input attacker-controlled.

## 15. Replay và freshness

Một payload serialized hợp lệ có thể được gửi lại nhiều lần. Điều này đặc biệt nguy hiểm với command, payment, provisioning, permission change và job có side effect.

Kiểm soát:

- Nonce hoặc idempotency key duy nhất theo principal/operation.
- Timestamp và giới hạn clock skew.
- Sequence/version cho event stream.
- Expiry ngắn cho command nhạy cảm.
- Dedupe store có tenant/producer scope.
- Authorization lại tại thời điểm consumer thực hiện side effect.
- Không xem signature là cơ chế chống replay.

Với queue retry, phân biệt retry hợp lệ của cùng message với replay do attacker. Idempotency phải được thiết kế theo business operation và resource, không chỉ theo raw message ID.

## 16. Parser resource exhaustion

Ngay cả parser không tạo class tùy ý vẫn có thể bị lạm dụng để tiêu thụ CPU, memory hoặc stack.

Payload có thể chứa:

- Kích thước rất lớn hoặc field lặp nhiều lần.
- Cấu trúc nested sâu.
- Object graph có nhiều reference hoặc cycle.
- YAML alias/anchor expansion.
- XML entity expansion hoặc external lookup.
- Collection cardinality cực lớn.
- String/number vượt giới hạn.
- Compression ratio bất thường hoặc archive bomb ở lớp file trước parser.

Biện pháp:

- Giới hạn raw bytes trước parse.
- Giới hạn depth, token count, field count và collection size.
- Đặt timeout, CPU/memory limit và cancellation.
- Tắt external entity/network/file resolution nếu không cần.
- Giới hạn decompression ratio và số entry archive.
- Dùng parser có bảo trì và security advisory rõ.
- Tách parser xử lý file phức tạp vào sandbox/workload ít quyền.

## 17. Deserialization trong cache và session

Cache/session store thường được xem là nội bộ, nhưng nhiều thành phần có thể ghi dữ liệu vào đó.

Rủi ro:

- Một endpoint cho phép ghi session blob hoặc cache entry.
- Cache credential dùng chung giữa nhiều service.
- Cache namespace không phân tenant hoặc environment.
- Session store bị truy cập từ workload có quyền rộng.
- Dữ liệu legacy còn dùng format native sau khi code đã thay đổi.
- Restore cache snapshot nạp lại object cũ hoặc class không còn được hỗ trợ.

Biện pháp:

- Không deserialize native object từ cache có writer không hoàn toàn tin cậy.
- Dùng JSON/schema/primitive và DTO versioned.
- Bảo vệ cache bằng ACL, TLS, network isolation và credential riêng.
- Tách namespace theo service/environment/tenant phù hợp.
- Không cho client điều khiển cache key hoặc raw serialized value.
- Có migration và expiry cho format legacy.
- Kiểm tra session integrity, expiry, rotation và revocation độc lập.

## 18. Deserialization trong queue và event bus

Message queue tạo khoảng cách thời gian giữa producer và consumer. Producer có thể đã bị xâm nhập hoặc message có thể bị replay, redrive hay ghi vào DLQ.

Kiểm tra:

- Producer identity và quyền publish topic.
- Consumer có allowlist schema/type không?
- Message có tenant, audience, version và correlation ID không?
- Có thể publish trực tiếp vào topic từ service khác không?
- DLQ và replay tool có quyền rộng không?
- Consumer có chạy với service identity mạnh hơn producer không?
- Retry có lặp side effect hoặc bỏ qua authorization mới không?

Consumer phải xác minh schema, producer context và authorization trước side effect. Không tin message chỉ vì broker đã xác thực kết nối producer; quyền publish topic không chứng minh producer được phép yêu cầu mọi business operation.

## 19. Deserialization trong file import và backup

File serialized có thể tồn tại lâu và được xử lý sau khi dependency hoặc runtime thay đổi.

Kiểm soát:

- Xác minh nguồn file và quyền upload.
- Dùng format export/import có schema ổn định.
- Không load native object graph từ file người dùng hoặc partner.
- Scan file và giới hạn kích thước/decompression trước parse.
- Xử lý parser trong sandbox không có secret hoặc quyền production rộng.
- Validate schema/version và owner/tenant mapping.
- Không tự động thực thi plugin, script hoặc callback được nhúng trong file.
- Ghi audit file hash, source, parser version và kết quả import.
- Tách backup restore privilege khỏi application runtime identity.

Backup là dữ liệu nhạy cảm và có thể chứa object cũ. Restore pipeline cần được kiểm tra như một entry point riêng; không mặc định backup do tổ chức lưu trữ thì an toàn để deserialize bằng runtime hiện tại.

## 20. Deserialization trong RPC và service-to-service

RPC framework có thể dùng protocol binary, generated stub, reflection hoặc polymorphic payload. Generated schema giúp giới hạn kiểu dữ liệu nhưng vẫn cần kiểm soát version, field size và producer trust.

Nguyên tắc:

- Dùng schema contract và code generation được quản lý.
- Hạn chế dynamic type registration và reflection-based class loading.
- Xác thực workload identity và audience ở service boundary.
- Giới hạn payload size, depth và timeout.
- Validate enum, field range và unknown field behavior.
- Authorization lại theo resource/action ở service nhận.
- Theo dõi schema compatibility và deprecation.
- Không forward native serialized object qua nhiều trust boundary nếu không cần.

## 21. Defense in depth

Một thiết kế tốt kết hợp nhiều lớp:

1. **Format:** chọn format dữ liệu thuần/schema-first thay native object graph.
2. **Parser:** dùng thư viện được hỗ trợ, safe mode và giới hạn resource.
3. **Type control:** allowlist type/subtype, tắt auto-type và reflection lookup từ input.
4. **Schema validation:** kiểm tra version, field, type, length, range và invariant.
5. **Authenticity:** xác minh producer/signature/MAC khi protocol yêu cầu.
6. **Freshness:** chống replay bằng nonce, expiry, sequence hoặc idempotency.
7. **Authorization:** kiểm tra principal, tenant, resource và action trước side effect.
8. **Isolation:** chạy parser/file decoder trong sandbox với quyền tối thiểu.
9. **Resource limits:** size, depth, CPU, memory, timeout và concurrency.
10. **Monitoring:** log parser failure, type rejection, resource limit và producer identity.
11. **Lifecycle:** cập nhật dependency, loại bỏ legacy format và migrate dữ liệu cũ.

Không có một lớp đơn lẻ thay thế các lớp còn lại. Ví dụ, schema validation không ngăn gadget chain nếu native object đã được khởi tạo; signature không chống replay; sandbox không thay thế authorization.

## 22. Kiểm kê và review code

Tìm các API và call site liên quan serialization/deserialization trong source, framework config và dependency.

Các từ khóa có thể hữu ích tùy ngôn ngữ:

- Java: `ObjectInputStream`, `readObject`, `readResolve`, XMLDecoder và thư viện JSON có polymorphic typing.
- .NET: `BinaryFormatter`, legacy formatter, `TypeNameHandling` và custom converter.
- PHP: `unserialize`, `__wakeup`, `__destruct`.
- Python: `pickle.loads`, `pickle.load`, `shelve` và serializer dựa trên pickle.
- Ruby: `Marshal.load`.
- YAML: loader hỗ trợ custom object/tag construction.
- XML: DTD, external entity và parser feature flags.
- Framework/RPC: polymorphic type metadata, reflection binder và dynamic class registry.

Review thêm:

- Entry point gọi parser và caller có thể kiểm soát bytes không?
- Input có đi qua signature/integrity check không và key do ai quản lý?
- Parser có tạo arbitrary type hoặc object callback không?
- Có dependency gadget tiềm năng trong runtime classpath không?
- Parser chạy với quyền file/network/cloud nào?
- Có size/depth/time/memory limit không?
- Sau parse có bind vào domain model hoặc thực hiện side effect không?
- Có fallback sang legacy parser khi lỗi không?

Static search chỉ là bước khám phá. Cần trace data flow và xác minh call site thực tế; tên hàm không đủ để kết luận có thể khai thác.

## 23. Kiểm thử unsafe deserialization có kiểm soát

Kiểm thử cần xác định service, parser, format, version, source và side effect được phép. Dùng fixture vô hại trong môi trường cô lập; không chạy gadget payload hoặc serialized object độc hại trên production.

Quy trình tham khảo:

1. **Xác nhận scope:** liệt kê endpoint, queue, cache, file importer, RPC và parser.
2. **Xác định format:** ghi library/version, native object behavior, type metadata và schema.
3. **Xác định producer:** anonymous client, authenticated user, partner, service hoặc internal job.
4. **Review call path:** xác minh bytes có đến native deserializer và quyền process.
5. **Kiểm tra safe mode:** dùng fixture hợp lệ và type ngoài allowlist vô hại để xác minh parser từ chối.
6. **Kiểm tra schema:** field thừa, type sai, version không hỗ trợ, duplicate key và enum không hợp lệ.
7. **Kiểm tra resource limit:** payload lớn, nesting sâu và collection count trong giới hạn test được duyệt.
8. **Kiểm tra integrity:** thay đổi byte, signer không hợp lệ và key ID không được phép phải bị từ chối.
9. **Kiểm tra replay:** gửi lại message/command test và xác minh idempotency/nonce.
10. **Kiểm tra authorization:** principal hợp lệ nhưng không có quyền trên resource/tenant vẫn bị từ chối.
11. **Kiểm tra isolation:** parser không có quyền đọc secret hoặc gọi internal endpoint không cần thiết.
12. **Kiểm tra error handling:** lỗi parse không trả stack trace, classpath hoặc secret.
13. **Kiểm tra logging:** ghi parser/version/source/reason code nhưng không log raw secret/payload nhạy cảm.
14. **Retest:** xác minh parser mới, schema và policy được áp dụng trên mọi consumer.

Không dùng payload thực thi lệnh, file access hoặc SSRF trên môi trường thật để chứng minh gadget. Có thể xác minh class/type bị từ chối, quyền sandbox và dependency bằng test harness vô hại hoặc config review.

## 24. Incident response khi nghi ngờ unsafe deserialization

Khi có dấu hiệu parser bị lạm dụng:

1. Xác định entry point, format, parser/library version và consumer bị ảnh hưởng.
2. Bảo toàn request metadata, message ID, file hash, trace và log đã redact.
3. Xác định producer identity và thời điểm payload được nhận.
4. Cô lập worker/parser nếu có dấu hiệu thực thi hoặc truy cập bất thường.
5. Thu hồi credential/service token có thể đã bị lộ.
6. Kiểm tra file, network egress, process activity và downstream API access.
7. Xác định data/asset có thể bị đọc, sửa hoặc xóa theo quyền process.
8. Dừng replay/redrive message nghi ngờ; quarantine file và DLQ liên quan.
9. Chuyển sang parser/schema an toàn hoặc disable chức năng nếu cần.
10. Rebuild/redeploy workload từ artifact tin cậy.
11. Rotate key/secret và xác minh persistence nếu có evidence.
12. Kiểm tra dữ liệu, audit và business transaction có bị thay đổi không.
13. Cập nhật inventory, detection và regression test.

Không xóa payload hoặc log trước khi bảo toàn evidence theo incident process. Không kết luận RCE chỉ từ một parse exception; xác minh process, file/network behavior và identity activity.

## 25. Ghi nhận finding và ưu tiên xử lý

Một finding unsafe deserialization nên ghi:

- Entry point/source và trust boundary.
- Format, parser/library/version và call site.
- Input có thể bị attacker kiểm soát đến mức nào.
- Native object/type behavior và callback liên quan.
- Dependency/classpath và runtime privilege.
- Parser resource limit và isolation.
- Asset, identity và side effect có thể bị ảnh hưởng.
- Evidence, confidence và điều kiện chưa xác minh.
- Remediation, owner, due date và retest.

| Phát hiện | Tác động có thể có | Hướng xử lý |
|---|---|---|
| Native object deserializer nhận client input | Gadget chain hoặc object injection | Thay bằng schema/DTO và parser an toàn |
| Polymorphic auto-type mở rộng | Khởi tạo subtype ngoài dự kiến | Tắt auto-type, allowlist subtype |
| YAML loader cho phép arbitrary object tags | Object construction ngoài ý muốn | Safe loader và tag allowlist |
| Python pickle từ cache/queue shared | Code execution trong consumer context | Chuyển sang JSON/schema và bảo vệ producer |
| Parser không giới hạn depth/size | CPU/memory exhaustion | Parser limits và isolation |
| Signed payload không có freshness | Replay command hợp lệ | Nonce, expiry, sequence/idempotency |
| Parser chạy với quyền cloud rộng | Pivot tới secret/data/control plane | Least privilege và sandbox |
| Legacy format không có owner | Rủi ro tồn tại lâu và khó vá | Inventory, migration và retirement date |

Ưu tiên theo khả năng attacker kiểm soát input, object-instantiation behavior, quyền process, asset reachability và blast radius. Nếu parser xử lý dữ liệu public nhưng chạy với quyền đọc secret toàn hệ thống, cần ưu tiên giảm privilege ngay cả khi chưa chứng minh gadget chain cụ thể.

## 26. Ví dụ: message queue xử lý job serialized

Một nền tảng có API nhận yêu cầu tạo report. API ghi message vào queue; worker đọc message, deserialize thành object `ReportJob` và dùng service identity để truy vấn dữ liệu tenant.

Thiết kế ban đầu có rủi ro nếu queue producer có thể ghi native object blob, worker dùng polymorphic deserialization và service identity đọc nhiều tenant. Một producer bị xâm nhập có thể gửi dữ liệu được chế tạo để kích hoạt behavior ngoài dự kiến hoặc yêu cầu job với tenant/resource không hợp lệ.

Thiết kế cải thiện:

- Message dùng JSON/protobuf schema có version và field allowlist.
- Producer identity được xác minh và chỉ có quyền publish operation được cấp.
- Tenant context được tạo từ membership đã xác minh, không lấy trực tiếp từ message.
- Worker parse thành DTO dữ liệu thuần và giới hạn payload size/depth.
- Worker re-authorize resource/tenant trước khi truy vấn hoặc export.
- Job ID có idempotency và expiry để chống replay.
- Worker chạy non-root, không có secret hoặc network permission không cần thiết.
- DLQ/replay tool có quyền riêng và audit.
- Parser error, schema mismatch và producer identity được log có kiểm soát.

Trong test, nhóm gửi message có field lạ, operation không hỗ trợ, tenant giả và message trùng. Worker từ chối input không hợp lệ trước side effect; message hợp lệ chỉ xử lý resource trong tenant được xác minh.

## 27. Theo dõi thay đổi và lifecycle

Rủi ro deserialization có thể tăng khi dependency, runtime, schema hoặc producer thay đổi.

Theo dõi:

- Parser/deserializer library và version.
- Native serialization API mới xuất hiện trong source.
- Dependency transitive và gadget-relevant class thay đổi.
- Polymorphic type registry, auto-type và custom tag config.
- Message schema/version và producer permission.
- File import/export format và legacy migration.
- Cache/session store writer và ACL.
- Parser size/depth/time limit và sandbox permission.
- Runtime identity, network egress và secret access.
- Security advisory, deprecation và end-of-support.
- Exception cho legacy data và ngày loại bỏ.

Đưa schema, type allowlist và parser configuration vào version control. Mọi thay đổi làm mở rộng type được phép hoặc thêm producer cần security review. Dùng dependency scanning và static search để phát hiện native deserializer mới.

## 28. Những hiểu lầm thường gặp

- **“Dữ liệu Base64 là an toàn.”** Base64 chỉ là encoding, không xác thực nguồn hoặc nội dung.
- **“Dữ liệu đến từ queue nội bộ là đáng tin.”** Producer hoặc broker credential có thể bị xâm nhập.
- **“Chỉ cần validate field sau deserialize.”** Object hook có thể đã chạy trước validation.
- **“JSON không có rủi ro deserialization.”** JSON vẫn có schema, type confusion, mass assignment và resource exhaustion risk.
- **“Chữ ký hợp lệ nghĩa payload an toàn.”** Producer có thể bị compromise, payload có thể replay hoặc parser vẫn unsafe.
- **“Blocklist vài class là đủ.”** Gadget có thể nằm trong dependency mới hoặc chain khác.
- **“Không tìm thấy gadget nghĩa không có rủi ro.”** Native object loading và resource exhaustion vẫn cần kiểm soát.
- **“Safe YAML loader giải quyết mọi vấn đề.”** Cần kiểm tra tag, alias, depth, size và version cụ thể.
- **“Parser lỗi chỉ gây 400.”** Exception có thể làm lộ thông tin hoặc tiêu thụ tài nguyên.
- **“Sandbox thay thế việc chọn format an toàn.”** Sandbox giảm blast radius nhưng không loại bỏ parser bug hoặc data corruption.
- **“Internal cache không có attacker writer.”** Nhiều service và endpoint có thể ghi cache gián tiếp.
- **“Nâng version parser là đủ.”** Cần kiểm tra call site, type policy, schema và quyền runtime.

## 29. Checklist unsafe deserialization review

- [ ] Đã inventory mọi source serialized input: API, cookie, file, cache, queue, RPC và database chưa?
- [ ] Đã xác định format, parser, library/version và consumer chưa?
- [ ] Có native object deserialization hoặc arbitrary type construction không?
- [ ] Input có thể bị client/partner/producer không tin cậy kiểm soát không?
- [ ] Có gadget-relevant dependency, callback, magic method hoặc custom converter không?
- [ ] Polymorphic auto-type/reflection/class loading có bị tắt hoặc allowlist hẹp không?
- [ ] Có dùng DTO/schema-first và tách transport model khỏi domain object không?
- [ ] Validation diễn ra trước mọi side effect và object binding nhạy cảm chưa?
- [ ] Integrity/signature/MAC có trust root, key rotation và scope rõ không?
- [ ] Replay có nonce, expiry, sequence hoặc idempotency không?
- [ ] Parser có giới hạn bytes, depth, field count, CPU, memory và timeout không?
- [ ] XML external entities/YAML aliases/custom tags được kiểm soát chưa?
- [ ] Parser/file worker có sandbox, non-root và least privilege không?
- [ ] Queue consumer xác minh producer, tenant, schema và authorization trước side effect không?
- [ ] Cache/session store có ACL, namespace và writer identity rõ ràng không?
- [ ] Error/log có tránh lộ payload, secret, classpath và stack trace không?
- [ ] Dependency/advisory và legacy format có owner/lifecycle không?
- [ ] Test bao phủ invalid type, schema mismatch, size/depth limit, replay và authorization chưa?
- [ ] Incident response có quarantine, revoke, isolate và evidence preservation không?
- [ ] Exception legacy có owner, compensating control và deadline loại bỏ không?

## Kết luận

Unsafe deserialization xuất hiện khi hệ thống tái tạo object hoặc cấu trúc phức tạp từ dữ liệu không đáng tin mà không giới hạn type, schema, resource và behavior. Rủi ro không chỉ nằm ở parser mà còn ở dependency, callback, identity và quyền của process sau khi dữ liệu được khôi phục. Ưu tiên format schema-first và DTO dữ liệu thuần; giới hạn type, size và depth; xác minh producer, freshness và authorization; cô lập parser; đồng thời duy trì inventory và regression test. Cách tiếp cận này giảm nguy cơ object injection, gadget chain, replay, resource exhaustion và pivot tới asset có giá trị.
