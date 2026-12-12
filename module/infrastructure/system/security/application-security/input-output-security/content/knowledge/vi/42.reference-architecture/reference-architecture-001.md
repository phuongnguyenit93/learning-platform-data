# Validation tại API boundary và domain boundary

Một ứng dụng nhận dữ liệu từ HTTP API, message queue, batch import, CLI, webhook và các service nội bộ. Mỗi nguồn có format và mức tin cậy khác nhau, nhưng tất cả cuối cùng đều có thể làm thay đổi trạng thái nghiệp vụ. Nếu chỉ kiểm tra request ở controller, một đường vào khác có thể bỏ qua validation. Nếu chỉ dựa vào domain model, request sai cấu trúc có thể đi quá sâu vào hệ thống trước khi bị từ chối.

Kiến trúc an toàn đặt validation ở nhiều ranh giới với trách nhiệm riêng. **API boundary** kiểm tra dữ liệu có đúng giao thức và hợp đồng của endpoint hay không, rồi chuyển thành command có kiểu rõ ràng. **Domain boundary** bảo vệ invariant của mô hình nghiệp vụ bất kể dữ liệu đến từ API, queue, job hay test. Hai lớp bổ sung cho nhau: API boundary bảo vệ contract và giảm input bất thường; domain boundary bảo vệ tính đúng đắn của trạng thái nghiệp vụ.

Validation không thay thế authentication, authorization, canonicalization, sanitization hoặc output encoding. Một request có thể đúng schema nhưng caller không có quyền sửa resource; một giá trị có thể đúng kiểu nhưng URL vẫn trỏ tới host không được phép; một chuỗi hợp lệ vẫn phải được encode đúng context khi render.

## 1. Hai boundary giải quyết hai câu hỏi khác nhau

| Boundary | Câu hỏi chính | Trách nhiệm điển hình | Ví dụ |
|---|---|---|---|
| API/transport boundary | Request có hợp lệ theo giao thức và contract của endpoint không? | Parse, giới hạn kích thước, schema, kiểu, required/optional, unknown field, định dạng và chuyển đổi sang command | `quantity` là integer trong miền cho phép; JSON không có field lạ |
| Application/use-case boundary | Actor có được phép thực hiện thao tác trên resource này không? | Authentication context, authorization, orchestration và kiểm tra điều kiện của use case | User chỉ được cập nhật hồ sơ thuộc tenant của mình |
| Domain boundary | Thay đổi này có giữ invariant của nghiệp vụ không? | Value object, aggregate/entity methods, domain rules và state transition | Đơn hàng đã đóng không thể thêm dòng hàng; số dư không thể âm nếu domain cấm |
| Persistence boundary | Trạng thái có đáp ứng ràng buộc lưu trữ không? | Transaction, foreign key, unique/check constraints, optimistic locking | Hai request đồng thời không tạo hai mã đơn trùng nhau |

Trong bài này, API boundary là ranh giới tiếp nhận representation từ bên ngoài; domain boundary là ranh giới tạo hoặc thay đổi object nghiệp vụ có invariant. Application/use-case và persistence vẫn cần được xét để thấy vị trí của authorization và race condition, nhưng không thay thế hai lớp validation chính.

### 1.1. API boundary kiểm tra hình dạng và hợp đồng

API boundary thường kiểm tra:

- Request có đúng method, content type, encoding và protocol contract không.
- Body/header/query có nằm trong giới hạn byte, số field và thời gian xử lý không.
- JSON/XML/form có parse được theo grammar không.
- Field bắt buộc, optional, nullable, kiểu, enum, format và miền số có đúng schema không.
- Unknown field được từ chối hay bỏ qua theo policy của endpoint.
- String có độ dài tối đa, array có số phần tử tối đa và nested object có độ sâu cho phép không.
- Representation có được canonicalize theo một quy tắc xác định trước khi so sánh/lookup không.

API boundary không nên quyết định một entity có được chuyển trạng thái hay không bằng cách chỉ kiểm tra vài field trong request. Nó cũng không nên nhận các trường server-owned như `tenantId`, `ownerId`, `role`, `balance` hoặc `approvedBy` chỉ vì entity có các thuộc tính đó.

### 1.2. Domain boundary bảo vệ invariant

Domain boundary kiểm tra những điều luôn phải đúng với nghiệp vụ, bất kể nguồn gọi:

- Một order không có tổng tiền âm.
- Một account không thể rút vượt số dư nếu domain không cho overdraft.
- Một booking chỉ được xác nhận khi còn chỗ và trạng thái hiện tại cho phép.
- Một khoảng thời gian phải có `start` trước `end`.
- Một quantity phải lớn hơn zero và không vượt giới hạn nghiệp vụ.
- Một trạng thái chỉ chuyển theo các cạnh được phép của state machine.
- Một aggregate không được tham chiếu entity thuộc phạm vi tenant khác nếu invariant đó thuộc domain.

Domain không nên tin rằng mọi caller đã chạy đúng controller validator. Một queue consumer, scheduled job, admin command hoặc code nội bộ có thể gọi trực tiếp domain service. Constructor, factory, value object và aggregate method cần giữ invariant ngay tại nơi tạo hoặc thay đổi trạng thái.

## 2. Pipeline validation nhiều lớp

Một luồng xử lý request có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[HTTP / Queue / CLI / Import] --> B[Transport limits and parser]
    B --> C[API or adapter schema validation]
    C --> D[Typed command]
    D --> E[Authentication and authorization]
    E --> F[Domain value objects and invariants]
    F --> G[Aggregate state transition]
    G --> H[Transaction and persistence constraints]
    H --> I[Response or event serialization]
```

Mỗi bước có một nhiệm vụ cụ thể:

1. **Transport limits:** từ chối body/header quá lớn, timeout và protocol framing không hợp lệ trước khi tiêu thụ quá nhiều tài nguyên.
2. **Parser:** biến representation thành cấu trúc dữ liệu theo grammar chuẩn; parser không tự tạo class tùy ý.
3. **API schema:** xác nhận request khớp contract của endpoint/version và chỉ nhận field được phép.
4. **Typed command:** chuyển dữ liệu đã parse thành input có kiểu, bỏ khỏi command các trường không được client điều khiển.
5. **Authentication/authorization:** xác định actor và quyền trên action/resource cụ thể.
6. **Domain validation:** tạo value object, kiểm tra invariant và state transition.
7. **Persistence:** ghi trong transaction và dựa vào constraint/locking để bảo vệ tính nhất quán dưới concurrency.
8. **Output:** tạo response/event DTO và serialize/encode theo format, context đích.

Không phải mọi luồng đều bắt đầu bằng HTTP. Message consumer vẫn cần kiểm tra envelope/schema ở adapter boundary trước khi tạo command; domain invariants vẫn phải chạy khi command được thực thi.

## 3. Thiết kế API boundary

API boundary là nơi representation không tin cậy đi vào ứng dụng. Mục tiêu là biến input linh hoạt thành một command nhỏ, rõ ràng và có kiểu, không để request object đi sâu vào domain.

### 3.1. Giới hạn trước khi parse

Trước schema validation, áp dụng giới hạn cho:

- Tổng request body bytes và header bytes.
- Số lượng header, query parameter và form field.
- Độ dài từng string và số phần tử array.
- Độ sâu object/array lồng nhau.
- Thời gian đọc body, parse và validate.
- Kích thước sau giải nén nếu có content encoding.

Schema validator thường chạy sau khi parser đã cấp phát object; vì vậy `maxLength` hoặc `maxItems` không thay thế body limit ở server/proxy. Với file upload, giới hạn stream trong lúc nhận thay vì chỉ kiểm tra sau khi đã lưu toàn bộ file.

### 3.2. Parse thành `unknown`, sau đó validate

Ở ngôn ngữ có static typing, đừng ép kiểu payload bằng type assertion rồi coi như hợp lệ. `as CreateOrderInput` chỉ thay đổi cách compiler nhìn object; nó không kiểm tra dữ liệu runtime.

Ví dụ TypeScript với Zod:

```ts
import { z } from 'zod';

const CreateOrderRequest = z.object({
  productId: z.string().uuid(),
  quantity: z.number().int().min(1).max(50),
  note: z.string().max(300).optional()
}).strict();

type CreateOrderRequest = z.infer<typeof CreateOrderRequest>;

function parseCreateOrder(body: unknown): CreateOrderRequest {
  const result = CreateOrderRequest.safeParse(body);
  if (!result.success) {
    throw new RequestValidationError('INVALID_CREATE_ORDER');
  }
  return result.data;
}
```

`.strict()` trong ví dụ yêu cầu từ chối unknown field. Nếu API chọn ignore unknown field vì compatibility, phải cấu hình rõ và vẫn chỉ map các field được khai báo; không merge object request vào entity. Không bật coercion hoặc default ngầm nếu chúng có thể làm thay đổi ý nghĩa input.

### 3.3. Phân biệt absent, null và value

JSON có thể biểu diễn field bị thiếu, `null` hoặc một giá trị cụ thể. Các trạng thái này có ý nghĩa khác nhau:

| Trạng thái | Ý nghĩa thường gặp trong request |
|---|---|
| Absent | Không cung cấp field; với PATCH thường có nghĩa giữ nguyên |
| `null` | Xóa/clear field nếu contract cho phép nullable; nếu không thì validation error |
| Value | Client yêu cầu đặt field thành giá trị cụ thể |

Không dùng default của schema để vô tình ghi đè field bị thiếu trong PATCH. Với PUT, định nghĩa rõ representation đầy đủ hay semantics thay thế. API contract phải nói rõ behavior; domain method vẫn quyết định thay đổi đó có hợp lệ không.

### 3.4. Unknown field và allowlist theo operation

Không dùng một request DTO chung cho create, update, admin update và response. Ví dụ, response có thể trả `status`, nhưng client update profile không được ghi `status`; API admin có thể có command riêng để thay đổi status sau authorization.

| Operation | Field client có thể gửi | Field do server/domain quyết định |
|---|---|---|
| Tạo order | `productId`, `quantity`, `note` | `orderId`, `customerId`, `unitPrice`, `total`, `status`, `createdAt` |
| Cập nhật profile | `displayName`, `bio` | `ownerId`, `tenantId`, `role`, `verifiedAt` |
| Hủy order | `reason` nếu contract cho phép | Actor, quyền hủy, trạng thái mới, `cancelledAt` |
| Phê duyệt | `decisionNote` hoặc dữ liệu yêu cầu | `approvedBy`, kết quả policy, thời điểm phê duyệt |

Field allowlisting ở API boundary giúp ngăn mass assignment. Tuy nhiên, domain boundary vẫn phải kiểm tra invariant vì command có thể được tạo từ nguồn khác.

### 3.5. Validation format khác validation meaning

API schema có thể kiểm tra email đúng format, UUID hợp lệ hoặc URL parse được. Nhưng các câu hỏi sau cần policy/use case/domain phù hợp:

- Email có thuộc tài khoản hiện tại hoặc đã được xác minh không?
- UUID có trỏ tới resource caller được phép truy cập không?
- URL có được phép dùng scheme/host/port này trong chức năng cụ thể không?
- Product có đang bán, còn hàng và được phép đặt trong region này không?
- Ngày bắt đầu có hợp lệ với lịch nghiệp vụ và timezone không?

Đừng gộp mọi kiểm tra vào một regex hoặc một schema khổng lồ. Format validation ở adapter; semantic policy ở application/domain theo đúng quyền sở hữu của quy tắc.

## 4. Thiết kế domain boundary

Domain boundary bảo vệ invariant gần nơi trạng thái được tạo hoặc thay đổi. Domain model nên cung cấp API có ý nghĩa nghiệp vụ thay vì cho phép caller set thuộc tính tùy ý.

### 4.1. Value object bảo vệ giá trị cơ bản

Value object đại diện cho một giá trị đã thỏa quy tắc nội tại. Ví dụ `Quantity` không thể bằng zero hoặc âm:

```ts
class Quantity {
  private constructor(readonly value: number) {}

  static create(value: number): Quantity {
    if (!Number.isSafeInteger(value) || value < 1 || value > 50) {
      throw new DomainRuleError('QUANTITY_OUT_OF_RANGE');
    }
    return new Quantity(value);
  }
}
```

API boundary có thể đã kiểm tra integer và range, nhưng `Quantity.create()` vẫn bảo vệ domain khi được gọi từ queue, import hoặc test. Nếu giới hạn 50 là quy tắc thay đổi theo product/region, có thể chuyển phần policy phụ thuộc context sang domain service/use case; value object giữ invariant thật sự của kiểu `Quantity`.

### 4.2. Aggregate bảo vệ state transition

Không cho controller gán trực tiếp `order.status = 'CANCELLED'`. Aggregate nên cung cấp method thể hiện thao tác hợp lệ:

```ts
type OrderStatus = 'DRAFT' | 'CONFIRMED' | 'SHIPPED' | 'CANCELLED';

class Order {
  private constructor(
    readonly id: string,
    private status: OrderStatus,
    private readonly lines: OrderLine[]
  ) {}

  cancel(reason: string): void {
    if (this.status === 'SHIPPED' || this.status === 'CANCELLED') {
      throw new DomainRuleError('ORDER_CANNOT_BE_CANCELLED');
    }
    if (reason.trim().length === 0 || reason.length > 300) {
      throw new DomainRuleError('INVALID_CANCELLATION_REASON');
    }
    this.status = 'CANCELLED';
  }
}
```

Ví dụ rút gọn: trong hệ thống thực tế, authorization xác định actor có quyền hủy order trước khi gọi method; aggregate bảo đảm trạng thái hiện tại cho phép hủy. Nếu reason là nội dung người dùng, khi hiển thị hoặc log vẫn phải encode/redact theo context.

### 4.3. Invariant liên quan nhiều object

Một số quy tắc cần nhiều dữ liệu: tổng số lượng không vượt hạn mức, một booking không chiếm quá sức chứa, hai thời điểm không chồng lấn, hoặc một account chỉ có một primary address. Đặt quy tắc tại aggregate/domain service có đủ dữ liệu để kiểm tra, và dùng transaction/locking khi nhiều request có thể thay đổi dữ liệu đồng thời.

Không đưa mọi business rule vào API schema vì schema chỉ nhìn thấy request hiện tại, không đảm bảo có trạng thái database mới nhất. Ví dụ `availableSeats > 0` cần đọc trạng thái hiện tại và bảo vệ cập nhật đồng thời; kiểm tra một lần ở controller có thể bị race condition.

### 4.4. Domain không nên phụ thuộc HTTP

Domain error nên mô tả lỗi nghiệp vụ như `ORDER_ALREADY_SHIPPED`, `QUANTITY_OUT_OF_RANGE` hoặc `INVALID_STATE_TRANSITION`. HTTP adapter ánh xạ chúng thành status phù hợp như `409` hoặc `422`; message consumer có thể ánh xạ thành retry/dead-letter policy khác.

Không ném `BadRequestException` hoặc trả `Response` trực tiếp từ entity. Điều này giữ domain có thể được gọi từ HTTP, queue, batch job và CLI mà không phụ thuộc transport.

## 5. Phân biệt validation với authorization

Validation hỏi dữ liệu có đúng hình dạng và quy tắc hay không. Authorization hỏi actor hiện tại có quyền thực hiện action trên resource cụ thể hay không. Hai kiểm tra phải độc lập.

Ví dụ request sau có thể đúng schema:

```json
{
  "documentId": "d7e9f4a0-2d5a-4f22-8b15-11f20d9b7b10",
  "title": "Kế hoạch quý"
}
```

Nhưng UUID hợp lệ không chứng minh document thuộc tenant của caller. Use case cần tải resource trong phạm vi actor, kiểm tra quyền, rồi gọi domain method:

```ts
async function renameDocument(
  input: RenameDocumentCommand,
  actor: AuthenticatedActor
) {
  const document = await documents.findByIdAndTenant(
    input.documentId,
    actor.tenantId
  );
  if (!document) throw new ResourceNotFoundError();

  await authorization.require(actor, 'document:rename', document);
  document.rename(input.title);
  await documents.save(document);
}
```

`actor.tenantId` lấy từ identity context đã xác thực, không lấy từ request. `document.rename()` có thể bảo vệ invariant như title không rỗng và trạng thái document cho phép đổi tên. Authorization kiểm tra quyền; domain method bảo vệ trạng thái hợp lệ.

Không dùng domain invariant thay cho authorization. Một thao tác có thể hợp lệ về mặt nghiệp vụ nhưng caller không có quyền thực hiện. Ngược lại, caller có role phù hợp vẫn không được phép làm một transition vi phạm domain state.

## 6. Canonicalization và validation theo đúng thứ tự

Một số giá trị có nhiều representation tương đương: URL percent-encoding, Unicode normalization, hostname casing hoặc path separator. Nếu validation kiểm tra một representation nhưng lookup/routing dùng representation khác, policy có thể bị bypass.

Quy trình tổng quát:

1. Parse theo grammar của format bằng parser chuẩn.
2. Tạo canonical representation theo quy tắc đã định nghĩa cho loại dữ liệu đó.
3. Validate allowlist/format trên representation canonical.
4. Dùng cùng representation cho lookup, authorization và xử lý tiếp theo.
5. Giữ raw input riêng chỉ khi thật sự cần audit, với redaction và access control.

Không canonicalize tùy tiện mọi string. Email, username, URL path, filesystem path và Unicode identifier có quy tắc khác nhau. Domain cần nhận value object đã được canonicalize theo policy phù hợp, không tự đoán cách decode.

### 6.1. Ví dụ URL

API boundary có thể parse URL bằng URL parser chuẩn, kiểm tra scheme và tạo `ValidatedCallbackUrl`. Domain/use case có thể áp dụng policy cho callback destination theo tenant hoặc integration. Khi server thực hiện fetch, cần thêm egress/SSRF control, redirect policy và DNS/IP validation ở nơi thực hiện kết nối; URL schema hợp lệ không tự bảo vệ khỏi SSRF.

### 6.2. Không dùng sanitize thay validation

Xóa ký tự lạ rồi tiếp tục xử lý có thể làm hai input khác nhau thành cùng một giá trị hoặc biến input sai thành một giá trị khác ý nghĩa. Với identifier, enum, host hoặc path, thường nên từ chối representation không hợp lệ theo allowlist. Sanitization dành cho việc tạo nội dung an toàn trong một output context cụ thể, ví dụ HTML rich text; nó không thay thế API/domain validation.

## 7. Các adapter khác cũng cần API-boundary validation

Domain boundary bảo vệ invariant dùng chung, nhưng mỗi adapter vẫn phải parse và validate contract của nguồn dữ liệu.

| Adapter | Validation tại boundary | Tiếp theo |
|---|---|---|
| HTTP REST | Method, content type, body limit, schema, header/query và field allowlist | AuthZ, command và domain invariants |
| GraphQL | Input type, resolver argument, depth/complexity và request limits | AuthZ theo resolver/resource và domain invariants |
| Message queue | Envelope/schema version, producer identity, message size, timestamp/replay policy | Idempotency, use case và domain invariants |
| Webhook | Signature, timestamp/replay window, schema và size limit | Mapping event, authorization/trust policy và domain invariants |
| CSV/batch import | Encoding, column schema, row count, cell type và duplicate policy | Domain validation theo từng record và transaction/batch policy |
| CLI/admin tool | Argument parsing, config schema và operator identity | Permission check, command và domain invariants |
| Internal service call | Typed contract vẫn cần runtime trust boundary nếu dữ liệu đi qua network/process | Service authorization và domain invariants |

Không đánh dấu dữ liệu là trusted chỉ vì nó đến từ queue hoặc service nội bộ. Producer có thể lỗi, bị compromise hoặc phát message cũ; schema/version và domain invariant vẫn cần được kiểm tra.

## 8. Tránh validation trùng lặp nhưng vẫn bảo vệ invariant

Đặt cùng một regex ở controller, service, entity và database có thể tạo nhiều nguồn sự thật. Nhưng bỏ domain validation vì controller đã kiểm tra cũng không an toàn. Cách phân chia tốt là:

- API schema kiểm tra contract cụ thể và trả lỗi phù hợp với client.
- Value object chứa quy tắc nội tại của một kiểu giá trị.
- Aggregate method bảo vệ transition và invariant của trạng thái.
- Domain service chứa quy tắc cần phối hợp nhiều aggregate khi thực sự thuộc domain.
- Database constraint bảo vệ uniqueness, referential integrity và invariant có thể biểu diễn ở storage.

API validator có thể gọi cùng value object factory để tránh viết lại quy tắc cơ bản, nhưng adapter vẫn cần chuyển lỗi thành response an toàn. Đừng để domain model phụ thuộc schema library hoặc HTTP framework chỉ để dùng chung validator.

### 8.1. Tránh TOCTOU và race condition

Kiểm tra ở API boundary có thể xảy ra trước khi transaction bắt đầu. Trạng thái database có thể thay đổi giữa lúc kiểm tra và lúc ghi. Ví dụ, hai request cùng đọc `availableSeats = 1`, cả hai đều pass ở controller rồi cùng đặt chỗ.

Domain operation cần chạy trong transaction phù hợp, dùng row lock, optimistic version hoặc conditional update để chỉ một thao tác thành công. Database constraint là lớp bảo vệ cuối cùng cho invariant mà storage có thể diễn đạt.

Không coi một lần validation là giấy phép vĩnh viễn. Các điều kiện phụ thuộc trạng thái cần được kiểm tra trong cùng transaction hoặc cơ chế concurrency có semantics tương đương.

## 9. Error handling ở từng boundary

Lỗi ở API boundary và domain boundary nên có phân loại khác nhau để client và monitoring hiểu đúng.

| Nguồn lỗi | Ví dụ | HTTP mapping thường gặp |
|---|---|---|
| Protocol/parser | JSON malformed, unsupported content type | `400` hoặc `415` |
| API schema | Required field thiếu, type mismatch, unknown field theo strict policy | `400` hoặc `422` theo contract |
| Authentication | Credential thiếu hoặc không hợp lệ | `401` |
| Authorization | Actor không đủ quyền | `403` hoặc `404` theo resource disclosure policy |
| Domain invariant | Order đã đóng, quantity vượt quy tắc nghiệp vụ | `409` hoặc `422` theo semantics |
| Concurrency/precondition | ETag/version không còn khớp | `412` hoặc `409` theo contract |
| Persistence constraint | Unique conflict hoặc transaction conflict | Map sang lỗi nghiệp vụ/`409` khi xác định được; nếu không thì `500` |
| Unexpected failure | Bug hoặc lỗi không phân loại | `500` với response an toàn |

Không trả stack trace, SQL, tên class, đường dẫn nội bộ hoặc raw input trong error response. Dùng error code ổn định, field path đã lọc và request ID nội bộ. Không log password, token, cookie hoặc payload nhạy cảm khi ghi parser/domain exception.

## 10. Kiểm thử API boundary và domain boundary

Mỗi boundary cần test đúng trách nhiệm. API tests chứng minh adapter từ chối request sai contract; domain tests chứng minh invariant không thể bị phá qua bất kỳ caller nào.

### 10.1. API boundary tests

- Body malformed, content type sai và encoding không hỗ trợ.
- Body/header quá lớn, nesting sâu, array quá nhiều phần tử.
- Missing, null, empty và value cho từng field.
- Kiểu sai, enum lạ, number vượt range và string quá dài.
- Unknown field, nested overposting và server-owned fields.
- Duplicate JSON key hoặc form parameter theo parser policy.
- Canonicalization edge cases cho URL/path/identifier.
- Error response không echo raw input hoặc secret.

### 10.2. Domain boundary tests

- Tạo value object với boundary value hợp lệ và không hợp lệ.
- Gọi aggregate method từ trạng thái cho phép và không cho phép.
- Invariant liên quan nhiều entity hoặc tổng số lượng.
- Domain command đến từ queue/CLI vẫn bị kiểm tra như HTTP command.
- Concurrent update không phá uniqueness, balance hoặc capacity.
- Domain error không phụ thuộc HTTP status/framework.

### 10.3. Integration tests xuyên boundary

Test một request từ HTTP adapter tới persistence và xác minh:

1. Input sai schema bị từ chối trước khi gọi use case.
2. Input đúng schema nhưng actor không có quyền không tạo side effect.
3. Input đúng schema và được phép nhưng vi phạm domain invariant bị domain từ chối.
4. Request hợp lệ tạo trạng thái hợp lệ và audit record đúng.
5. Response DTO không lộ server-owned hoặc secret field.
6. Các đường queue/import gọi cùng use case/domain và giữ invariant tương đương.

Không chỉ assert HTTP status. Đọc lại state trong test database, kiểm tra event phát ra và xác minh không có side effect khi request bị từ chối.

## 11. Ví dụ luồng hoàn chỉnh

Ví dụ tạo order cho thấy trách nhiệm được chia rõ:

```ts
// API adapter: parse và validate contract.
const CreateOrderRequest = z.object({
  productId: z.string().uuid(),
  quantity: z.number().int().min(1).max(50)
}).strict();

async function postOrder(req: Request, actor: AuthenticatedActor) {
  const parsed = CreateOrderRequest.safeParse(req.body);
  if (!parsed.success) throw new RequestValidationError('INVALID_ORDER_INPUT');

  // Use case: lấy identity/resource từ nguồn tin cậy và authorize.
  await authorization.require(actor, 'order:create');
  const product = await products.findAvailableInRegion(
    parsed.data.productId,
    actor.region
  );
  if (!product) throw new ResourceNotFoundError();

  // Domain: tự bảo vệ invariant khi tạo aggregate.
  const quantity = Quantity.create(parsed.data.quantity);
  const order = Order.create({
    customerId: actor.subjectId,
    product,
    quantity
  });

  await unitOfWork.run(async () => {
    await orders.add(order);
  });

  return toOrderResponse(order);
}
```

Đoạn mã chỉ minh họa trách nhiệm từng lớp. `products.findAvailableInRegion()` cần truy vấn trong phạm vi actor và xử lý trạng thái hiện tại; `Order.create()` phải kiểm tra tổng tiền, quantity và invariant của aggregate; transaction cần bảo vệ các ràng buộc có thể bị race. Request không được gửi `customerId`, `unitPrice`, `total` hoặc `status` để quyết định các field server-owned.

Nếu cùng thao tác được gọi từ queue, consumer validate message schema rồi tạo cùng command/use case; domain factory và aggregate method vẫn chạy. Không copy logic domain sang consumer để có hai phiên bản invariant khác nhau.

## 12. Checklist kiến trúc

### API/adapter boundary

- [ ] Mọi entry point có parser và schema/contract rõ ràng.
- [ ] Body, header, depth, count, timeout và decompression có giới hạn trước hoặc trong parse.
- [ ] Payload được xem là `unknown` cho tới khi runtime validation thành công.
- [ ] DTO riêng theo endpoint/operation; unknown field policy được tài liệu hóa.
- [ ] Absent, `null` và value có semantics rõ; PATCH không bị default ghi đè.
- [ ] Server-owned field không được nhận từ client hoặc bind vào entity.
- [ ] Canonicalization được định nghĩa theo loại dữ liệu và dùng nhất quán.
- [ ] Lỗi API boundary không echo raw payload, token hoặc secret.

### Application/use-case boundary

- [ ] Actor lấy từ authentication context đã xác minh.
- [ ] Authorization kiểm tra action, resource, tenant và field-level policy khi cần.
- [ ] Resource được tải trong phạm vi actor trước khi thay đổi.
- [ ] Idempotency/replay policy được áp dụng cho operation cần thiết.

### Domain boundary

- [ ] Value object bảo vệ invariant nội tại của giá trị.
- [ ] Aggregate constructor/factory không tạo trạng thái không hợp lệ.
- [ ] State transition chỉ qua method nghiệp vụ có kiểm soát.
- [ ] Domain không phụ thuộc HTTP framework hoặc schema library.
- [ ] Domain invariants chạy với mọi adapter: HTTP, queue, batch và CLI.
- [ ] Quy tắc phụ thuộc trạng thái được kiểm tra trong transaction/concurrency control phù hợp.

### Persistence và output

- [ ] Database constraints bảo vệ uniqueness/referential integrity và invariant phù hợp.
- [ ] Transaction/locking/versioning xử lý race condition.
- [ ] Response/event DTO chỉ chứa field được phép.
- [ ] Serialization và output encoding phù hợp format/context đích.
- [ ] Log/audit redaction và error mapping không làm lộ dữ liệu nhạy cảm.

## 13. Các anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách sửa |
|---|---|---|
| Chỉ validate ở controller | Queue/CLI/import có thể bypass | Domain tự bảo vệ invariant; mọi adapter có schema riêng |
| Chỉ validate trong domain | Request sai cấu trúc đi sâu, lỗi khó trả cho client | API boundary parse/schema trước khi tạo command |
| Type assertion thay runtime validation | Payload sai vẫn được xử lý như kiểu đúng | Parse `unknown` bằng schema/runtime validator |
| Bind request trực tiếp vào entity | Mass assignment và thay đổi field server-owned | DTO allowlist và mapping tường minh |
| Domain trả HTTP response | Domain phụ thuộc transport, khó tái sử dụng | Domain error độc lập và adapter mapping |
| Authorization nằm trong schema | Schema không biết identity/resource permission đầy đủ | Authorization ở use case với actor và resource |
| Check trạng thái trước transaction | TOCTOU/race condition | Kiểm tra và cập nhật trong transaction/locking |
| Sanitize mọi input bằng một helper | Sai grammar/context và mất dữ liệu | Validation/canonicalization/sanitization/encoding riêng theo mục đích |
| Chỉ dựa vào DB constraint | Lỗi nghiệp vụ khó hiểu và phát hiện quá muộn | Domain validation cộng persistence constraints |

## 14. Kết luận

API boundary biến representation không tin cậy thành command có kiểu theo contract cụ thể; domain boundary bảo vệ invariant bất biến của nghiệp vụ tại nơi tạo hoặc thay đổi trạng thái. Application/use-case boundary xác minh actor có quyền thực hiện action trên resource; persistence bảo vệ tính nhất quán khi có concurrency. Khi mỗi lớp giữ đúng trách nhiệm, các đường vào HTTP, queue, import và CLI đều dùng chung quy tắc nghiệp vụ mà không buộc domain phụ thuộc một giao thức.

Hãy validate cấu trúc sớm ở adapter, giữ field allowlist và giới hạn parser, sau đó kiểm tra invariant trong value object/aggregate và thực hiện thay đổi trong transaction phù hợp. Không nhầm validation với authorization hoặc output encoding. Thiết kế này giúp dữ liệu được kiểm tra đúng nơi, lỗi được phân loại rõ và trạng thái nghiệp vụ vẫn hợp lệ dù request đến từ bất kỳ entry point nào.
