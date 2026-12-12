# Validate sau deserialize trước business logic

Deserialization chuyển dữ liệu bên ngoài thành cấu trúc mà chương trình có thể sử dụng: object, array, string, number, boolean hoặc kiểu dữ liệu của thư viện. Quá trình này chỉ chứng minh rằng parser có thể đọc biểu diễn theo một định dạng nhất định. Nó không chứng minh dữ liệu có đúng schema, đúng miền giá trị, đúng trạng thái nghiệp vụ hay được phép dùng cho hành động mà client yêu cầu.

Vì vậy, sau khi deserialize, ứng dụng phải validate cấu trúc và dữ liệu trước khi chuyển sang business logic. Hãy parse thành data transfer object (DTO) hoặc cấu trúc dữ liệu thuần, kiểm tra kiểu, field bắt buộc, field không được phép, độ dài, số lượng phần tử, enum và quan hệ giữa các field. Sau đó canonicalize những giá trị cần chuẩn hóa, kiểm tra lại invariant và mới gọi service nghiệp vụ. Authorization vẫn là bước riêng: một payload hợp lệ không chứng minh actor có quyền thực hiện hành động.

Một ranh giới quan trọng khác là **parser/deserializer phải an toàn trước khi validation chạy**. Nếu thư viện deserialize có thể khởi tạo class tùy ý, gọi constructor/hook, tải type theo metadata hoặc phân giải external entity, tác động nguy hiểm có thể xảy ra ngay trong lúc deserialize. Validation sau đó không thể hoàn tác side effect đã xảy ra. Ưu tiên định dạng dữ liệu thuần và parser được cấu hình an toàn; không dùng native object deserialization không tin cậy.

## Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt parsing/deserialization, schema validation, semantic validation và authorization.
- Thiết kế pipeline trong đó dữ liệu chỉ tới business logic sau khi qua các lớp kiểm tra.
- Dùng DTO/schema allowlist thay vì deserialize trực tiếp vào domain entity.
- Kiểm tra type, shape, required/optional field, unknown field, enum và giới hạn dữ liệu.
- Xử lý duplicate key, numeric precision, Unicode, timestamp và dữ liệu lồng nhau.
- Nhận diện polymorphic deserialization, type metadata, gadget chain và unsafe native formats.
- Giới hạn kích thước, độ sâu, số phần tử và chi phí parse để chống resource exhaustion.
- Kiểm thử parser, validator, business invariants và authorization độc lập.

## 1. Deserialize không đồng nghĩa với validate

Giả sử API nhận JSON để tạo yêu cầu chuyển hàng:

~~~json
{
  "recipient": "Nguyen An",
  "quantity": 2,
  "deliveryMode": "standard"
}
~~~

Parser có thể đọc JSON thành object. Nhưng object vẫn có thể thiếu field, chứa field sai kiểu, có giá trị ngoài miền, có field nhạy cảm mà client không được đặt hoặc mâu thuẫn với trạng thái đơn hàng.

| Giai đoạn | Câu hỏi | Ví dụ |
|---|---|---|
| Parsing | Byte/text có đúng cú pháp định dạng không? | JSON có dấu ngoặc và dấu phẩy hợp lệ |
| Deserialization | Biểu diễn được chuyển thành cấu trúc dữ liệu nào? | JSON object thành object/array |
| Schema validation | Cấu trúc và từng field có đúng hợp đồng không? | quantity là integer trong miền cho phép |
| Canonicalization | Có cần chuẩn hóa biểu diễn trước khi so sánh không? | Mã định danh được chuẩn hóa theo quy tắc |
| Semantic validation | Các giá trị có thỏa invariant nghiệp vụ không? | Ngày kết thúc không trước ngày bắt đầu |
| Authorization | Actor có được phép làm việc này trên resource đó không? | User chỉ sửa tài liệu thuộc tenant của mình |
| Business logic | Có thể thực hiện hành động đã được kiểm tra không? | Tạo đơn và cập nhật tồn kho |

Các giai đoạn có thể được triển khai trong nhiều lớp code, nhưng ranh giới phải rõ. Không gọi business service với object chưa qua schema và semantic validation.

### Ví dụ payload hợp cú pháp nhưng không hợp lệ

~~~json
{
  "recipient": 42,
  "quantity": -900,
  "deliveryMode": "teleport",
  "isAdmin": true,
  "unitPrice": 0.01
}
~~~

JSON này hoàn toàn hợp cú pháp. Tuy nhiên, recipient sai kiểu; quantity ngoài miền; deliveryMode không thuộc enum; isAdmin và unitPrice có thể là field client không được đặt. Nếu ứng dụng chỉ deserialize rồi map object vào entity, client có thể sửa các thuộc tính nội bộ.

## 2. Pipeline an toàn trước business logic

Một luồng xử lý thường có các bước:

~~~text
HTTP bytes
   |
   v
Transport limits and media-type checks
   |
   v
Safe parser / data-only deserializer
   |
   v
Schema and type validation
   |
   v
Canonicalization of selected fields
   |
   v
Semantic and cross-field validation
   |
   v
Authentication + authorization
   |
   v
Business service
   |
   v
Persistence / external side effects
~~~

Một số kiểm tra phải diễn ra trước deserialize: giới hạn kích thước body, giới hạn sau giải nén, xác minh content type, cấu hình parser và giới hạn depth nếu parser hỗ trợ. Sau deserialize, validate schema và miền dữ liệu. Trước side effect, kiểm tra invariant nghiệp vụ và quyền của actor.

Không nên coi một middleware tên validate là đủ. Hãy xác định nó chạy trước hay sau parser, kiểm tra field nào, có bỏ qua route nào và business service có thể được gọi từ đường khác không.

### Mẫu handler

~~~javascript
async function createOrderHandler(request, response) {
  const rawBody = await readBodyWithLimit(request, 64 * 1024);
  const parsed = parseJsonDataOnly(rawBody);

  const result = createOrderSchema.safeParse(parsed);

  if (!result.success) {
    return response.status(400).json({
      error: "invalid_request"
    });
  }

  const command = canonicalizeCreateOrder(result.data);
  validateOrderInvariants(command);

  const actor = await authenticateRequest(request);
  await authorizeCreateOrder(actor, command);

  const created = await orderService.create(actor, command);
  return response.status(201).json(toOrderResponse(created));
}
~~~

Các helper là pseudocode theo ý tưởng; cần dùng API giới hạn body, parser và schema validator phù hợp framework. Điểm chính là service chỉ nhận command đã kiểm tra. Không chuyển request object hoặc raw parsed object trực tiếp vào entity.

## 3. Dùng DTO/schema allowlist

DTO xác định dữ liệu mà một operation được phép nhận. Schema nên mô tả field rõ ràng, không lấy mọi property từ client rồi truyền xuống model.

Ví dụ với TypeScript và một schema validator:

~~~typescript
const createOrderSchema = z.object({
  recipient: z.string().min(1).max(120),
  quantity: z.number().int().min(1).max(20),
  deliveryMode: z.enum(["standard", "express"]),
  deliveryDate: z.string().datetime({ offset: true })
}).strict();

type CreateOrderCommand = z.infer<typeof createOrderSchema>;
~~~

Trong ví dụ, strict mode từ chối field không khai báo như isAdmin, unitPrice hoặc tenantId. Một API khác có thể chọn strip unknown fields, nhưng lựa chọn phải tường minh và nhất quán. Với field có ảnh hưởng quyền hoặc trạng thái, từ chối unknown field thường giúp phát hiện client gửi payload sai hợp đồng.

### Không deserialize thẳng vào domain entity

Tránh mô hình:

~~~java
// Rủi ro: dữ liệu client có thể map vào field nội bộ của entity
Order order = objectMapper.readValue(body, Order.class);
orderRepository.save(order);
~~~

Entity có thể chứa ownerId, tenantId, status, approvalState, internalPrice hoặc audit fields. Client không nên quyết định các field đó qua payload.

Dùng request DTO riêng:

~~~java
CreateOrderRequest request =
    objectMapper.readValue(body, CreateOrderRequest.class);

validateCreateOrderRequest(request);

Order order = new Order();
order.setRecipient(request.getRecipient());
order.setQuantity(request.getQuantity());
order.setDeliveryMode(request.getDeliveryMode());
order.setTenantId(authenticatedActor.getTenantId());
~~~

Mapping rõ ràng giúp code review thấy field nào được client cung cấp và field nào do server quyết định. DTO không tự bảo vệ nếu deserializer vẫn có thể khởi tạo type nguy hiểm; cấu hình parser và type handling vẫn cần kiểm soát.

### Field bắt buộc, tùy chọn và null

Phân biệt ba trạng thái:

- Field bị thiếu.
- Field có giá trị null.
- Field có giá trị đúng kiểu.

Với PATCH, thiếu field có thể mang nghĩa giữ nguyên, còn null có thể mang nghĩa xóa. Với POST, field bắt buộc thường phải xuất hiện và không null. Định nghĩa semantics trong schema thay vì để mỗi handler tự đoán.

## 4. Kiểm tra type, shape và miền giá trị

Validation cần kiểm tra cả cấu trúc tổng thể và từng field.

| Loại dữ liệu | Kiểm tra cần có |
|---|---|
| String | Kiểu, độ dài, character set hoặc format theo mục đích |
| Integer | Integer thực, min/max, overflow và miền nghiệp vụ |
| Decimal | Precision/scale, miền và quy tắc tiền tệ |
| Boolean | Boolean thực, không ép mọi chuỗi không rỗng thành true |
| Enum | Chỉ giá trị đã công bố |
| Array | Kiểu phần tử, số phần tử tối đa, duplicate nếu có ý nghĩa |
| Object | Field cho phép, required/optional, depth và quan hệ lồng |
| Date/time | Format, timezone/offset, range và quy tắc lịch |
| Identifier | Parse theo UUID/ULID/schema ID, canonical form và ownership check |

### Không ép kiểu tùy tiện

Ví dụ, chuỗi "12abc" không nên được chuyển thành số 12 chỉ vì hàm parse số đọc phần đầu. Chuỗi "false" không nên được hiểu là true chỉ vì nó không rỗng. Giá trị null không nên tự biến thành zero hoặc empty string nếu hợp đồng không quy định.

Dùng parser có hành vi nghiêm ngặt và kiểm tra type trước khi chuyển đổi. Nếu API chủ ý chấp nhận chuỗi số, định nghĩa grammar và giới hạn rõ ràng, ví dụ chỉ chấp nhận chữ số ASCII, không dấu thập phân và không exponent.

### Numeric precision

JSON number thường được chuyển sang kiểu floating point trong nhiều runtime. Số nguyên lớn hơn miền safe integer có thể mất chính xác. Giá trị tiền tệ hoặc số định danh dài không nên được xử lý như floating point tùy tiện.

- Dùng integer units nhỏ nhất cho tiền khi miền cho phép.
- Dùng decimal type/library cho số thập phân chính xác.
- Dùng string theo schema cho identifier dài hoặc số có định dạng.
- Kiểm tra finite, integer, min/max và overflow trước khi dùng.
- Không cho NaN hoặc Infinity đi vào business logic nếu parser/framework có thể tạo chúng từ định dạng khác JSON.

## 5. Unknown fields và mass assignment

Nếu client gửi thêm field không có trong tài liệu API, ứng dụng phải có policy rõ: reject hoặc strip. Không tự động gán mọi field vào object model.

Ví dụ payload:

~~~json
{
  "displayName": "An",
  "role": "admin",
  "tenantId": "other-tenant",
  "approved": true
}
~~~

Một endpoint chỉ cho phép cập nhật displayName không được bind toàn bộ object vào user entity. Hãy validate DTO hẹp và mapping field cụ thể:

~~~javascript
const updateProfileSchema = z.object({
  displayName: z.string().min(1).max(80)
}).strict();

const parsed = updateProfileSchema.safeParse(requestBody);

if (!parsed.success) {
  throw new InvalidRequestError();
}

await profileService.updateDisplayName(
  authenticatedActor,
  parsed.data.displayName
);
~~~

Không dùng object spread hoặc mass assignment để chuyển input sang entity:

~~~javascript
// Không an toàn: thêm field client gửi vào domain object
Object.assign(user, requestBody);
~~~

Ngay cả khi schema strip unknown fields, mapping rõ ràng vẫn giúp giảm rủi ro khi schema thay đổi. Field role, tenant, owner, balance, price, permission và workflow state phải do server quyết định theo policy.

## 6. Canonicalization trước khi so sánh và áp dụng policy

Hai chuỗi có thể biểu diễn cùng một giá trị hoặc trông giống nhau nhưng có code point khác nhau. Nếu một lớp kiểm tra trước khi chuẩn hóa còn lớp khác dùng giá trị đã chuẩn hóa, policy có thể không nhất quán.

Ví dụ Unicode có thể có ký tự dựng sẵn hoặc chuỗi ký tự kết hợp. Mã định danh, username hoặc key so sánh cần một quy tắc canonicalization được xác định trước.

Một pipeline phù hợp:

1. Kiểm tra đầu vào là kiểu và encoding được hỗ trợ.
2. Áp dụng canonicalization đúng cho field đó.
3. Kiểm tra lại độ dài, character set và format trên giá trị canonical.
4. So sánh policy và uniqueness trên cùng dạng canonical.
5. Lưu một representation nhất quán, hoặc giữ cả raw và canonical nếu nghiệp vụ cần.

Không áp dụng cùng một phép chuẩn hóa cho mọi field. Không trim, lowercase hoặc Unicode-normalize password, bearer token, chữ ký, opaque identifier hay dữ liệu mà từng byte có ý nghĩa. Với domain/email/username, định nghĩa quy tắc case, Unicode và uniqueness theo chuẩn của sản phẩm.

### Ví dụ chuẩn hóa tên hiển thị

~~~javascript
function canonicalizeDisplayName(value) {
  return value.normalize("NFC").trim();
}

const canonicalName = canonicalizeDisplayName(parsed.displayName);
validateDisplayName(canonicalName);
~~~

NFC là một lựa chọn cho một số trường văn bản Unicode; không phải policy mặc định cho mọi định danh. Nếu sản phẩm cho phép khoảng trắng đầu/cuối hoặc cần giữ nguyên cách người dùng nhập, lưu raw value riêng và chỉ canonicalize trường so sánh. Luôn xác định giới hạn độ dài đo theo code point, grapheme hoặc đơn vị mà API công bố.

## 7. Semantic validation và invariant giữa nhiều field

Một schema có thể xác nhận từng field hợp lệ nhưng tổ hợp của chúng vẫn vô lý.

Ví dụ:

~~~json
{
  "startDate": "2026-12-20T09:00:00+07:00",
  "endDate": "2026-12-19T09:00:00+07:00",
  "quantity": 4,
  "deliveryMode": "standard"
}
~~~

Từng field có thể đúng kiểu và format, nhưng endDate sớm hơn startDate. Semantic validation kiểm tra quan hệ:

~~~javascript
function validateReservation(command) {
  const start = Date.parse(command.startDate);
  const end = Date.parse(command.endDate);

  if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) {
    throw new InvalidRequestError("invalid_date_range");
  }

  if (command.quantity > 4 && command.deliveryMode === "express") {
    throw new InvalidRequestError("unsupported_delivery_combination");
  }
}
~~~

Trong ví dụ, các quy tắc kết hợp được kiểm tra trước khi gọi service. Những invariant phụ thuộc trạng thái hiện tại của database, tồn kho hoặc quyền cần được kiểm tra ở service/transaction để tránh race condition. Không chỉ kiểm tra một lần ở handler rồi giả định trạng thái không đổi.

### Phân biệt validation với authorization

Validation trả lời "payload có hợp lệ theo hợp đồng không?". Authorization trả lời "actor này có quyền thực hiện hành động trên resource này không?". Một document ID đúng định dạng vẫn có thể thuộc tenant khác. Một role value nằm trong enum vẫn không có nghĩa client được phép tự đặt role.

## 8. Polymorphic deserialization và type metadata

Một số serializer hỗ trợ polymorphism: payload chứa metadata để chọn class hoặc subtype cần tạo. Nếu client có thể chỉ định tên class, type ID hoặc package tùy ý, parser có thể tạo object ngoài dự kiến.

Ví dụ cấu trúc nguy hiểm về mặt thiết kế:

~~~json
{
  "type": "ArbitraryRuntimeClass",
  "data": {
    "value": "untrusted"
  }
}
~~~

Không cho dữ liệu không tin cậy quyết định class name, assembly, package, module hoặc constructor được gọi. Một số native deserializer có thể kích hoạt constructor, setter, callback, hook hoặc gadget chain trong lúc tạo object. Khi side effect đã chạy, validation sau deserialize là quá muộn.

Nếu cần polymorphism, dùng discriminator hẹp và allowlist subtype:

~~~typescript
const eventSchema = z.discriminatedUnion("kind", [
  z.object({
    kind: z.literal("document.created"),
    documentId: z.string().uuid()
  }).strict(),
  z.object({
    kind: z.literal("document.archived"),
    documentId: z.string().uuid(),
    reasonCode: z.enum(["expired", "requested"])
  }).strict()
]);
~~~

Discriminator chỉ chọn một trong các shape đã định nghĩa. Không dùng reflection hoặc dynamic type loading từ chuỗi client gửi. Các subtype vẫn phải qua semantic validation và authorization.

## 9. Chọn định dạng và parser an toàn

Ưu tiên định dạng dữ liệu thuần như JSON hoặc protocol có schema rõ, dùng parser được duy trì và cấu hình theo threat model. Không deserialize object native từ nguồn không tin cậy nếu format có khả năng khởi tạo class hoặc gọi code.

Các rủi ro cần xem xét:

| Định dạng/cơ chế | Rủi ro cần kiểm soát |
|---|---|
| Java native serialization | Object graph và gadget chain; tránh deserialize dữ liệu không tin cậy |
| .NET BinaryFormatter và cơ chế tương tự | Có thể khởi tạo type và kích hoạt hành vi nguy hiểm; không dùng cho dữ liệu không tin cậy |
| Python pickle | Có thể thực thi code khi unpickle; không dùng cho input không tin cậy |
| PHP object unserialize | Magic method và object injection; tránh hoặc giới hạn type rất chặt |
| XML | DTD/external entity, entity expansion và external resource resolution |
| YAML | Tag/type constructor có thể tạo object; dùng safe mode và schema dữ liệu thuần |
| JSON | Type confusion, duplicate key, số lớn, object lồng và resource exhaustion |

Tên định dạng không tự đảm bảo an toàn. Cấu hình parser, phiên bản thư viện, extension, type resolver và cách map object mới quyết định behavior.

### XML và external entity

Nếu phải nhận XML, tắt DTD và external entity resolution khi tính năng không cần chúng. Không cho parser truy cập file local hoặc URL bên ngoài để phân giải entity/schema. Giới hạn entity expansion, depth và tổng kích thước. Kiểm tra parser thực tế và cấu hình framework; không chỉ dựa vào một flag trong ví dụ tài liệu.

### JSON duplicate keys

Một số JSON parser chấp nhận object có key trùng và chọn giá trị đầu hoặc cuối. Các hệ thống khác nhau có thể chọn khác nhau. Nếu payload được ký, kiểm tra policy, proxy và backend cần hiểu cùng một representation. Ưu tiên parser có thể phát hiện và từ chối duplicate key; nếu thư viện không hỗ trợ, cân nhắc parser khác hoặc thiết kế giao thức tránh ambiguity.

## 10. Giới hạn tài nguyên trước và sau deserialize

Một payload hợp cú pháp vẫn có thể gây cạn CPU, memory hoặc connection. Giới hạn cần đặt ở nhiều tầng:

- Giới hạn request body theo byte trước khi parse.
- Giới hạn kích thước sau giải nén, không chỉ compressed bytes.
- Giới hạn nesting depth và tổng số node nếu parser hỗ trợ.
- Giới hạn số key trong object và số phần tử trong array.
- Giới hạn độ dài string và tổng kích thước field.
- Giới hạn số object polymorphic và số reference trong graph.
- Timeout parse và giới hạn concurrency.
- Từ chối payload có kiểu hoặc encoding không hỗ trợ.

Ví dụ body limit phải được áp dụng khi đọc stream, không đợi buffer toàn bộ body vào memory rồi mới đo:

~~~javascript
const rawBody = await readBodyWithLimit(request, MAX_BODY_BYTES);
const parsed = safeJsonParser.parse(rawBody, {
  maxDepth: 32,
  rejectDuplicateKeys: true
});
~~~

API và option ở đây mang tính minh họa; chọn parser có hỗ trợ tương đương. Nếu parser không có depth/duplicate-key limit, đặt giới hạn ở gateway hoặc dùng parser phù hợp. Giới hạn phải dựa trên nhu cầu sản phẩm và kiểm thử tải, không chọn một con số tùy tiện.

### Decompression bomb

Nếu request hỗ trợ gzip hoặc content encoding khác, một body nhỏ sau truyền có thể nở rất lớn khi giải nén. Giới hạn cả compressed size, decompressed size, expansion ratio và thời gian giải nén. Không để một middleware giải nén vô hạn trước khi bộ giới hạn request chạy.

## 11. Kiểm tra encoding, Unicode và timestamp

Deserializer có thể chấp nhận nhiều biểu diễn hoặc chuyển đổi dữ liệu theo runtime. Cần thống nhất hợp đồng:

- Chỉ chấp nhận charset được công bố, thường UTF-8 cho JSON.
- Từ chối byte sequence không hợp lệ theo policy; tránh parser thay thế âm thầm thành ký tự khác nếu điều đó làm thay đổi định danh.
- Xác định cách xử lý Unicode normalization và control character theo field.
- Kiểm tra độ dài sau canonicalization vì chuẩn hóa có thể thay đổi số code point.
- Timestamp phải có timezone/offset rõ nếu biểu diễn thời điểm tuyệt đối.
- Không dùng local timezone của máy chủ để diễn giải chuỗi không có offset một cách ngầm định.
- Số lớn, decimal và identifier cần representation không mất chính xác.

Không áp dụng lowercase, trim hoặc normalization toàn cục cho payload. Field opaque như password, token, signature và binary digest phải được giữ nguyên theo giao thức.

## 12. Không tin dữ liệu đã deserialize từ queue hoặc database

Deserialization không chỉ diễn ra ở HTTP API. Ứng dụng có thể deserialize message từ queue, event bus, cache, file, import job, webhook, database JSON column hoặc backup.

Nguồn nội bộ không mặc nhiên đáng tin: tài khoản khác có thể ghi message, producer có thể lỗi, dữ liệu cũ có thể theo schema cũ, queue có thể chứa poison message hoặc hệ thống upstream có thể bị xâm nhập.

Với mỗi trust boundary:

- Xác minh producer/source và tính toàn vẹn message theo thiết kế.
- Kiểm tra schema version và compatibility.
- Validate sau deserialize như với request bên ngoài.
- Giới hạn retry và đưa poison message vào dead-letter queue theo policy.
- Không cho message quyết định class hoặc handler tùy ý.
- Kiểm tra idempotency và duplicate delivery.
- Xác thực actor/service identity và authorization cho side effect.

Message hợp schema vẫn có thể không được phép thực hiện hành động. Kiểm tra quyền và trạng thái hiện tại ở service xử lý.

## 13. Schema evolution và versioning

Payload có thể được tạo bởi client cũ hoặc producer mới. Schema version giúp ứng dụng biết representation nào đang được gửi và áp dụng migration rõ ràng.

- Có version hoặc event type ổn định trong envelope.
- Chỉ hỗ trợ các version đã công bố.
- Validate schema theo version trước khi chuyển thành command nội bộ.
- Migration dữ liệu cũ phải có bước chuyển đổi tường minh.
- Không tự động tin field mới chỉ vì parser bỏ qua unknown fields.
- Giữ compatibility theo policy; không cho version cũ bypass kiểm tra bảo mật.
- Ghi metric về version/validation failure mà không ghi raw payload.

Ví dụ:

~~~json
{
  "schemaVersion": 2,
  "eventType": "document.created",
  "payload": {
    "documentId": "7d3d2e6b-6a5e-4c6a-9c61-88e9e1f7a201"
  }
}
~~~

Envelope cũng phải qua schema validation. Không cho schemaVersion chỉ định class tùy ý hoặc tải schema từ URL do message cung cấp.

## 14. Error handling và observability

Validation error nên cho client biết field nào không hợp lệ ở mức cần thiết, nhưng không tiết lộ stack trace, parser internals hoặc dữ liệu nhạy cảm. Không phản hồi lại toàn bộ payload lỗi trong response hoặc log.

Một lỗi có thể trả về:

~~~json
{
  "error": "invalid_request",
  "details": [
    {
      "field": "quantity",
      "code": "out_of_range"
    }
  ],
  "requestId": "req_test_01"
}
~~~

Không echo raw value. Với field nhạy cảm như password, token hoặc dữ liệu cá nhân, không phản hồi giá trị đầu vào trong error details.

Log nên ghi schema version, operation, field path đã chuẩn hóa, error code, request ID và outcome. Không log toàn bộ object hoặc raw body. Nếu cần debug parser, dùng fixture giả và môi trường cô lập.

## 15. Kiểm thử validation sau deserialize

Kiểm thử phải xác nhận dữ liệu không thể đi vào business logic khi parse hoặc validation thất bại.

### Bộ test cấu trúc

- JSON sai cú pháp, body rỗng và content type không đúng.
- Field bắt buộc thiếu, null, sai type hoặc sai shape.
- Unknown field, field nội bộ và field lồng không được phép.
- Enum không hợp lệ, string quá dài, array quá lớn và object quá sâu.
- Duplicate JSON key và số vượt safe integer.
- Unicode normalization, control character và encoding lỗi.
- Timestamp không có timezone hoặc ngoài range.
- XML DTD/external entity nếu hệ thống nhận XML.
- Polymorphic discriminator lạ hoặc type metadata bất ngờ.
- Payload nén có expansion ratio lớn.

### Bộ test semantic và authorization

- Cross-field invariant bị vi phạm.
- Identifier đúng format nhưng thuộc tenant/user khác.
- Client cố đặt owner, role, price, balance hoặc workflow status.
- Message queue sai schema version hoặc producer không hợp lệ.
- Duplicate delivery và replay.
- State thay đổi giữa validation và transaction.
- Validation failure không tạo database write, message publish hoặc external side effect.

### Tiêu chí PASS

- Parser chỉ tạo data structure theo cấu hình an toàn; không khởi tạo type tùy ý.
- Payload vượt giới hạn bị từ chối trước khi tiêu thụ tài nguyên quá mức.
- Schema validation chạy trước business service.
- Unknown/sensitive fields được reject hoặc strip đúng policy.
- Canonicalization nhất quán và không làm biến đổi field opaque.
- Semantic invariant được kiểm tra trước side effect.
- Authorization độc lập với validation và dựa trên actor đã xác thực.
- Lỗi không echo raw payload hoặc secret.
- Log không chứa payload nhạy cảm.
- Regression/fuzz/property-based tests bao phủ parser và validator.

## 16. Ví dụ tổng hợp: command đã validate trước service

~~~typescript
const createTransferSchema = z.object({
  destinationAccount: z.string().regex(/^[A-Z0-9]{8,24}$/),
  amountMinor: z.number().int().min(1).max(50000000),
  currency: z.enum(["VND", "USD"]),
  memo: z.string().max(140).optional()
}).strict();

async function handleTransfer(request: Request) {
  const raw = await readBodyWithLimit(request, 16 * 1024);
  const parsed = safeJsonParser.parse(raw);

  const result = createTransferSchema.safeParse(parsed);
  if (!result.success) {
    throw new InvalidRequestError("invalid_transfer");
  }

  const command = {
    destinationAccount: result.data.destinationAccount,
    amountMinor: result.data.amountMinor,
    currency: result.data.currency,
    memo: result.data.memo
  };

  const actor = await authenticateRequest(request);
  await authorizeTransfer(actor, command.destinationAccount);
  validateTransferPolicy(actor, command);

  return transferService.execute(actor, command);
}
~~~

Ví dụ dùng integer đơn vị nhỏ nhất để tránh sai số floating point. Schema từ chối field không khai báo; command được dựng rõ ràng; actor được xác thực; authorization và policy được kiểm tra trước service. Trong hệ thống thực tế, kiểm tra số dư, hạn mức và trạng thái tài khoản phải diễn ra trong transaction hoặc cơ chế đồng bộ phù hợp để tránh race condition.

## 17. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Nghĩ parse thành công là payload hợp lệ | Parser chỉ kiểm tra cú pháp/representation | Schema và semantic validation trước business logic |
| Deserialize thẳng vào domain entity | Client có thể set field nội bộ hoặc quyền | DTO allowlist và mapping tường minh |
| Dùng native object deserialization cho input không tin cậy | Có thể khởi tạo type, hook hoặc gadget chain | Data-only format và parser an toàn |
| Cho payload chọn class/type tùy ý | Có thể kích hoạt object ngoài dự kiến | Discriminator và subtype allowlist |
| Chỉ validate ở frontend | Request có thể được gửi trực tiếp hoặc sửa | Validate lại ở server sau deserialize |
| Strip unknown field mà không có policy | Field nhạy cảm có thể bị âm thầm bỏ qua, che client lỗi | Reject hoặc strip theo hợp đồng; mapping field rõ |
| Dùng Object.assign/spread vào entity | Mass assignment có thể thay owner/role/status | DTO hẹp và explicit mapping |
| Chuẩn hóa mọi string | Có thể phá password, token, signature hoặc opaque ID | Canonicalize theo từng field |
| Không giới hạn body/depth/array | Có thể gây memory/CPU exhaustion | Giới hạn trước parse và sau giải nén |
| Tin JSON duplicate key được xử lý giống nhau | Parser có thể chọn first/last khác nhau | Reject duplicate hoặc thống nhất parser |
| Validate rồi mới kiểm tra quyền | Payload hợp lệ vẫn có thể truy cập resource trái phép | Authorization theo actor/resource |
| Chỉ validate ở handler | Queue, import hoặc internal path có thể bypass | Validate tại mỗi trust boundary |
| Trả raw parser exception | Lộ payload, schema và implementation detail | Error code an toàn và request ID |
| Không kiểm tra side effect khi validation fail | Có thể ghi DB hoặc publish message trước khi reject | Validate và authorize trước transaction/side effect |

## 18. Checklist thiết kế và code review

- [ ] Giới hạn request size trước khi buffer và parse; kiểm soát cả kích thước sau giải nén.
- [ ] Content type, charset và content encoding được kiểm tra theo hợp đồng.
- [ ] Parser/deserializer được duy trì và cấu hình an toàn; không bật external entity hoặc type loading tùy ý.
- [ ] Không dùng native object deserialization cho dữ liệu không tin cậy.
- [ ] Payload được deserialize thành DTO/data structure thuần, không map trực tiếp vào domain entity.
- [ ] Schema kiểm tra required/optional/null, type, shape, enum, range và length.
- [ ] Unknown fields và sensitive fields có policy reject/strip rõ ràng.
- [ ] Polymorphic type chỉ chọn subtype từ allowlist.
- [ ] Duplicate key, numeric precision, Unicode và timestamp có behavior được định nghĩa.
- [ ] Canonicalization chỉ áp dụng cho field cần thiết; field opaque được giữ nguyên.
- [ ] Semantic invariant và quan hệ giữa nhiều field được kiểm tra trước business service.
- [ ] Authorization được thực hiện riêng theo actor, tenant, resource và action.
- [ ] Mọi nguồn như HTTP, queue, file, cache và database đều validate tại trust boundary.
- [ ] Body size, nesting depth, array length, string length, timeout và concurrency được giới hạn.
- [ ] Validation failure không tạo persistence, publish hoặc external side effect.
- [ ] Error response và log không echo raw payload, secret hoặc exception nhạy cảm.
- [ ] Có fuzz/property-based/regression test cho parser, schema, semantic rule và authorization.

## Kết luận

Deserialize chỉ biến biểu diễn bên ngoài thành cấu trúc dữ liệu; nó không xác nhận cấu trúc đó phù hợp với hợp đồng hoặc an toàn cho nghiệp vụ. Hãy dùng parser an toàn để tạo data-only DTO, validate schema và giới hạn tài nguyên ngay sau deserialize, canonicalize có chọn lọc, kiểm tra invariant trước side effect, rồi xác thực và authorize actor trên resource. Không cho payload quyết định class, field nội bộ hoặc trạng thái quyền. Áp dụng cùng pipeline cho HTTP, queue, file và mọi nguồn dữ liệu bên ngoài; giữ regression test để bảo đảm business logic chỉ nhận command đã được kiểm tra.
