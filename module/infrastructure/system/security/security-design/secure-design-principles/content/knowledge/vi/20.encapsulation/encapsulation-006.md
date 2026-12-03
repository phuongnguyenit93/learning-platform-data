# Kiểm soát deserialization vào object: giữ ranh giới giữa dữ liệu và thẩm quyền

## 1. Vì sao deserialization là một quyết định thiết kế bảo mật?

**Deserialization** là quá trình diễn giải dữ liệu đã được biểu diễn ở dạng truyền tải hoặc lưu trữ (JSON, YAML, XML, binary, message, v.v.) thành cấu trúc mà chương trình có thể xử lý. Trong lập trình hướng đối tượng, kết quả có thể là map/dictionary, **DTO** (*Data Transfer Object*), hoặc một instance của class có hành vi và quyền truy cập tới trạng thái hệ thống.

Nếu ứng dụng chuyển thẳng dữ liệu ít tin cậy thành **domain object** hoặc **ORM entity** mà không xác định rõ những trường nào có thể thay đổi, người gửi có thể vô tình hoặc cố ý ảnh hưởng các thuộc tính nội bộ như `role`, `tenant_id`, `owner_id`, `credit_limit` hoặc `is_verified`. Với một số cơ chế native object deserialization, rủi ro còn nghiêm trọng hơn: việc tái tạo object có thể kích hoạt hành vi của class/library, dẫn tới thực thi logic không dự kiến ngay trong quá trình đọc dữ liệu.

Ví dụ một SaaS có endpoint cho phép sửa hồ sơ:

~~~http
PATCH /api/me/profile HTTP/1.1
Content-Type: application/json

{"display_name":"An","is_admin":true,"tenant_id":"tenant-B"}
~~~

Yêu cầu thực chất chỉ nên thay `display_name`, nhưng nếu framework tự động gắn tất cả key vào entity `User`, hai trường nội bộ có thể bị tác động. **JSON hợp lệ không đồng nghĩa thao tác nghiệp vụ được phép**. Ngay cả khi parser hoàn toàn không có lỗ hổng, **mass assignment/overposting** vẫn có thể phá ranh giới quyền.

Bài này nằm trong chương **Encapsulation** của module **Secure Design Principles**. Điểm cốt lõi của encapsulation là **không để người ngoài chỉnh trực tiếp trạng thái có tính bất biến hoặc chứa quyền**, mà chỉ cho phép thay đổi qua những phương thức có quy tắc rõ.

Liên hệ với các nguyên tắc thiết kế an toàn:

- **Least privilege:** input chỉ được ảnh hưởng các trường/hành động được cho phép; parser và worker có quyền tối thiểu.
- **Secure defaults:** không chấp nhận type, field, class hoặc chế độ parsing mở rộng chỉ vì caller không chỉ định.
- **Defense in depth:** giới hạn format/parser, DTO/schema, policy nghiệp vụ, transaction và database constraint.
- **Fail securely:** khi parse, xác thực kiểu hoặc kiểm tra quyền thất bại thì không tạo entity hoặc commit nửa chừng.
- **Trust boundaries:** nhận diện bước chuyển từ bytes không tin cậy sang dữ liệu có cấu trúc, rồi sang quyết định và state có thẩm quyền.
- **Attack surface reduction:** tránh deserializer quá tổng quát, class loading động và những entry point không cần.

**Mục tiêu học tập:** phân biệt parse dữ liệu với tái tạo object có hành vi, nhận diện mass assignment và polymorphic deserialization, thiết kế pipeline `bytes → DTO → authorization → domain command → persistence`, rồi kiểm thử tính toàn vẹn và phạm vi quyền trước khi triển khai.

## 2. Phân biệt parsing, deserialization, binding và hydration

Các từ này đôi khi bị dùng thay thế, nhưng sự khác biệt giúp xác định **điểm kiểm soát**:

| Bước | Mô tả | Ví dụ | Rủi ro |
|---|---|---|---|
| **Parsing** | Đọc cú pháp và tạo dạng cấu trúc cơ bản | `JSON.parse(...)` tạo object JavaScript thông thường | Quá tải parser, dữ liệu sai định dạng, nội dung/kiểu bất ngờ |
| **Deserialization** | Chuyển biểu diễn dữ liệu thành giá trị/đối tượng runtime | JSON → DTO; binary → object graph | Tạo type không mong muốn, callback/hook đặc biệt, type confusion |
| **Data binding** | Ánh xạ field của input vào thuộc tính/model | Body `role` → `user.role` | Mass assignment, overposting, bypass setter/validation |
| **Hydration** | Tái tạo entity hoặc object từ storage/ORM | Row DB → `UserEntity` | Giả định DB/cache đáng tin, trạng thái không hợp lệ, side effect khi dựng object |
| **Domain command** | Hành động nghiệp vụ được phép trên aggregate | `user.changeDisplayName(...)` | Quyền, trạng thái, invariants và đồng thời |
| **Persistence** | Commit thay đổi tới DB hoặc hệ thống khác | SQL `UPDATE`, event, object file | Sai tenant/owner, race, side effect một phần |

**Không phải mọi parser đều thực thi code**. Ví dụ `JSON.parse` chuẩn trong JavaScript tạo dữ liệu, không tự chọn một class ứng dụng rồi thực thi constructor tùy ý chỉ vì JSON có trường `type`. Nguy cơ có thể xuất hiện **sau đó** khi ứng dụng deep-merge, instantiate polymorphic type, gọi setter hoặc chuyển dữ liệu sang ORM.

Ngược lại, một số định dạng/cơ chế native object serialization chủ động tái dựng graph của object có hành vi. **Không được coi chúng tương đương với JSON DTO chỉ vì cùng có tên “deserialize”.**

### 2.1. Những điểm diễn ra chuyển mức tin cậy

~~~mermaid
flowchart LR
    U["Client / file / message không tin cậy"] --> B["Bytes và giới hạn kích thước"]
    B --> PARSE["Parser cấu hình an toàn"]
    PARSE --> DTO["DTO: schema và kiểu giới hạn"]
    DTO --> POLICY["Authentication + authorization"]
    POLICY --> CMD["Domain command / invariant"]
    CMD --> DB[("DB / event / storage")]
    POLICY --> AUDIT["Audit"]
    CMD --> AUDIT
~~~

Mũi tên **không có nghĩa dữ liệu tự nhiên trở thành đáng tin** khi đã được parse. Ở bước DTO, dữ liệu có thể hợp lệ về **hình dạng** nhưng chưa được phép dùng để thay đổi state. Chỉ sau khi policy và domain rules được áp dụng, hành động mới có cơ sở thực thi.

## 3. Threat model cho deserialization vào object

Trước khi chọn thư viện hay annotation, cần xác định:

1. **Nguồn input:** HTTP body, file import, email attachment, webhook, queue, cache, session, database, backup, event replay hay dữ liệu bên thứ ba?
2. **Ai kiểm soát bytes:** người dùng public, tenant member, partner, hệ thống nội bộ bị lỗi, operator hay workload có credential?
3. **Đích mapping:** map thuần, request DTO, domain entity, runtime class đa hình, object chứa connection/capability hay entity ORM?
4. **Tài sản bảo vệ:** role, tenant, owner, session, tiền, dữ liệu cá nhân, secret, workflow approval, database và hệ thống vận hành?
5. **Khả năng của kẻ tấn công:** thêm field, thay type, gửi object lồng sâu, gửi bản tin cũ, khai resource ID của tenant khác, lợi dụng parser hoặc gadget của dependency?
6. **Hành vi khi lỗi:** reject toàn bộ, default giá trị, truncate, ignore field, retry, hay fallback sang deserializer dễ dãi hơn?
7. **Điểm thực thi:** liệu input có được dùng ở các endpoint khác như batch, GraphQL, worker, cache restore và admin tool không?

### 3.1. Bảng đường tấn công

| Vùng | Ví dụ lỗi | Hậu quả |
|---|---|---|
| Native object deserializer | Khôi phục class không được dự kiến từ bytes của client | Side effect/thực thi hành vi nguy hiểm trong runtime |
| Polymorphic binding | Tin trường `@type` hoặc discriminator tự khai để chọn class có đặc quyền | Gọi nhầm loại command hoặc object có behavior khác |
| Auto-binding | Gán toàn bộ key vào `UserEntity` | Sửa `is_admin`, `owner_id`, `account_status` |
| ORM hydration/update | Dùng `merge`/`update` trực tiếp từ body | Bypass domain invariant và quyền trên field |
| Object ID/reference | Input chứa `customer_id` ngoài tenant | Tham chiếu/chỉnh dữ liệu của người khác |
| JavaScript deep merge | Nạp key đặc biệt vào prototype-bearing object | Prototype pollution và logic xử lý quyền sai |
| Data format ambiguity | Trùng key, kiểu số/chuỗi khác, unknown field bị lược bỏ | Policy và code hiểu dữ liệu khác nhau |
| Resource exhaustion | Lồng sâu, chuỗi quá lớn, collection khổng lồ | CPU/RAM/stack exhaustion, giảm availability |
| Queue/cache payload | Tin bản tin từ một producer ít quyền | Confused deputy, replay, sai state |
| Migration/legacy | Schema cũ cho phép field nay bị cấm | Bypass policy qua đường tương thích |

### 3.2. Các mục tiêu bảo mật phải tách riêng

- **Confidentiality:** field nhạy cảm không bị đọc/serialize trả về sai principal.
- **Integrity:** input không thể tự cấp role, sửa owner hoặc bỏ business invariant.
- **Availability:** parser, converter và object graph không thể tiêu thụ tài nguyên vô giới hạn theo yêu cầu chưa đáng tin.
- **Accountability:** thay đổi state có actor, source, action, resource và audit; deserializer không tạo side effect không có dấu vết.

Một hệ thống có parser chống crash tốt nhưng tự động ghi `is_admin=true` **vẫn không an toàn**; một hệ thống kiểm tra role đúng nhưng cho phép native deserialization không an toàn ở một endpoint nội bộ **vẫn có rủi ro nghiêm trọng**.

## 4. Tránh native object deserialization từ dữ liệu không đáng tin

Trong một số ngôn ngữ, cơ chế serialize object có thể biểu diễn **class identity, tham chiếu trong object graph và các hook đặc biệt khi tái tạo**. Với những định dạng như vậy, dữ liệu không đáng tin có thể dẫn tới hành vi vượt ngoài mục đích “đọc một cấu trúc dữ liệu”.

### 4.1. Ví dụ theo hệ sinh thái

| Nền tảng/cơ chế | Cảnh báo thiết kế | Hướng an toàn hơn |
|---|---|---|
| **Python `pickle`** | Pickle từ nguồn không đáng tin có thể kích hoạt thực thi khi load | Không unpickle input từ client; dùng JSON/format dữ liệu với schema rõ |
| **Java native `ObjectInputStream`** | Object graph/class và gadget trong classpath có thể gây side effect khi read | Không nhận native Java object stream không đáng tin; ưu tiên DTO schema, giới hạn class khi buộc dùng |
| **.NET BinaryFormatter** | Cơ chế không an toàn cho dữ liệu không đáng tin, đã bị loại bỏ/không hỗ trợ trong .NET hiện đại | Dùng serializer dựa trên schema/type giới hạn phù hợp nền tảng |
| **PHP `unserialize`** | Tái tạo object có thể kích hoạt magic methods/side effect | Không unserialize dữ liệu client; ưu tiên JSON DTO |
| **YAML loader cho phép constructor tùy ý** | YAML tag/type có thể dẫn đến object không được phép | Chọn safe loader chỉ hỗ trợ kiểu dữ liệu được cho phép |
| **XML binding / XStream-like object graph** | Type binding và XML parser config có thể mở bề mặt rộng | Giới hạn loại object được tạo; cấu hình parser an toàn, chú ý external entity |

**Các rủi ro cụ thể phụ thuộc phiên bản, thư viện, classpath và cấu hình.** Không thể kết luận mọi cách dùng JSON/YAML/XML đều an toàn hoặc mọi thư viện cùng có một cơ chế gadget. Nhưng **không để bytes của client quyết định một runtime class tùy ý** là nguyên tắc phòng ngừa quan trọng.

### 4.2. Ví dụ Python: không dùng pickle cho HTTP input

~~~python
# KHÔNG AN TOÀN: không bao giờ unpickle bytes người gọi không tin cậy.
import pickle

def ingest_blob_bad(raw_request_body: bytes):
    return pickle.loads(raw_request_body)
~~~

Hướng thay thế:

~~~python
# Mã minh họa: parse thành dữ liệu, sau đó áp schema/permission riêng.
import json

def parse_json_object(raw_request_body: bytes):
    if len(raw_request_body) > 16_384:
        raise ValueError("request too large")
    parsed = json.loads(raw_request_body)
    if not isinstance(parsed, dict):
        raise ValueError("expected JSON object")
    return parsed
~~~

**Không hiểu nhầm:** đoạn `json.loads` mới giải quyết một phần rủi ro **tạo class/hành vi tự động**, chưa kiểm tra kiểu từng field, trùng key, depth, tenant, role hoặc quyền nghiệp vụ. Các control còn lại sẽ được thiết kế ở những mục sau.

### 4.3. Nếu buộc phải đọc dữ liệu serialized legacy

Với hệ thống lưu dữ liệu cũ chưa thể thay đổi ngay:

1. Xác định nguồn, trust boundary, version và phạm vi dữ liệu thực sự được phép.
2. Tránh expose native deserializer trực tiếp qua HTTP, queue hoặc file upload bên ngoài.
3. Giảm tập class/type được tái dựng bằng cơ chế filtering/allowlist được thư viện hỗ trợ; **đừng coi đó là cam kết tuyệt đối** trước mọi lỗi runtime.
4. Cô lập tiến trình xử lý, giảm filesystem/network/credential và đặt resource limit nếu threat model yêu cầu.
5. Kiểm soát nguồn lưu, signature/integrity khi phù hợp; **chữ ký chỉ có ích nếu người ký là nguồn có thẩm quyền cho đúng loại dữ liệu**.
6. Có lộ trình chuyển sang format dữ liệu có schema và migration test, thay vì giữ legacy deserializer vô thời hạn.

**Không chỉ “ký pickle” rồi cho rằng mọi rủi ro biến mất**: nếu một producer có thẩm quyền thấp vẫn được phép tạo payload ký/đưa vào hệ thống, hoặc một kho signed blob bị lạm dụng, chữ ký không thay authorization cho việc tái tạo object.

## 5. JSON hợp lệ vẫn có thể dẫn tới mass assignment

**Mass assignment (overposting)** là lỗi khi server gán các trường của input trực tiếp lên một object chứa **nhiều thuộc tính hơn phạm vi caller được phép sửa**. Đây là lỗi ở **data binding/thiết kế domain**, không cần parser bị khai thác.

### 5.1. Anti-pattern: bind toàn bộ body vào UserEntity

~~~python
# KHÔNG AN TOÀN — minh họa, không dùng trong production.
def update_profile_bad(request, user_id):
    actor = authenticate(request)
    if actor is None:
        return response(401)

    user = orm.get(UserEntity, user_id)
    for field, value in request.json.items():
        setattr(user, field, value)
    orm.commit()
    return response(200)
~~~

Những điểm sai:

- Có authentication nhưng **không có object-level authorization**; `user_id` có thể thuộc người khác.
- Trường `role`, `tenant_id`, `is_verified` hoặc `password_hash` có thể bị gán nếu entity cho phép.
- Setter hoặc ORM hook có thể gây side effect khi được gọi với field không dự kiến.
- Thiếu kiểm tra loại dữ liệu, trạng thái, phiên bản và các business invariants.
- Code dùng **entity dùng chung cho DB và input contract**, làm rò boundary giữa request và trạng thái đáng tin.

Thêm `@Validated` hoặc một annotation schema chung lên entity **không tự ngăn** việc nhận field nguy hiểm nếu schema vẫn cho phép.

### 5.2. Phân loại field theo nguồn thẩm quyền

| Thuộc tính | Ai được quyết định? | Có nên nhận trực tiếp từ profile request? |
|---|---|---|
| `display_name` | Chủ hồ sơ trong phạm vi policy | Có, sau validation |
| `locale`, `timezone` | Chủ hồ sơ hoặc preference policy | Có, nếu hợp lệ |
| `tenant_id` | Server từ resource ownership/membership | Không |
| `owner_id` | Domain workflow có thẩm quyền | Không |
| `role`, `permissions` | Role grant/revoke workflow | Không |
| `email_verified` | Quy trình xác minh email | Không |
| `mfa_enabled` | Quy trình security enrollment | Không qua profile patch |
| `billing_status` | Billing workflow được cấp | Không |
| `created_at`, `version` | Persistence/domain lifecycle | Không, ngoài precondition version riêng |
| `is_deleted`, `is_admin` | Workflow có quyền cụ thể | Không |

Chìa khóa là **ownership của thuộc tính**. Không để tên field do caller chọn quyết định họ có quyền thực hiện action đó.

### 5.3. Những giải pháp cần tránh hiểu sai

- **Blacklist vài field nguy hiểm:** dễ bỏ sót trường mới hoặc alias; ưu tiên allowlist theo use case.
- **Đổi tên `is_admin` thành `_is_admin`:** không phải access control; JSON/ORM có thể vẫn bind.
- **Ẩn trường khỏi response:** không tự ngăn write qua request.
- **Kiểm tra role sau khi commit:** có thể đã phát event, gửi email hoặc ghi dữ liệu trái phép.
- **Tin giao diện client không hiển thị field:** client có thể tự gửi HTTP body.

## 6. Encapsulation bằng DTO và domain command riêng

Một cách thiết kế bền vững là **không nhận trực tiếp domain entity/ORM entity** từ dữ liệu người dùng. Hãy tạo **request DTO** dành riêng cho hành động, parse có giới hạn, validate, kiểm tra quyền rồi gọi phương thức domain.

~~~mermaid
flowchart TD
    R["HTTP request JSON"] --> L["Giới hạn bytes, content type, depth"]
    L --> PARSE["Parse kiểu cơ bản"]
    PARSE --> DTO["ProfilePatch DTO: display_name, timezone"]
    DTO --> V{"Schema/kiểu hợp lệ?"}
    V -- "Không" --> ERR["400/422, không side effect nghiệp vụ"]
    V -- "Có" --> AUTH{"Actor được sửa đúng user?"}
    AUTH -- "Không" --> DENY["403/404, không commit"]
    AUTH -- "Có" --> D["user.change_profile(...)"]
    D --> I{"Domain invariants và version?"}
    I -- "Không" --> CONFLICT["409 hoặc lỗi hợp đồng"]
    I -- "Có" --> DB["Scoped conditional UPDATE + audit"]
~~~

Ở mô hình này:

- **DTO** định nghĩa dữ liệu được phép đưa vào một action.
- **Validation** kiểm tra cú pháp, kiểu, kích thước, miền giá trị và các quan hệ schema.
- **Authorization** xác định principal có quyền action/resource đó không.
- **Domain object** chỉ đổi state qua phương thức bảo vệ invariants.
- **Persistence** phải giữ tenant/resource scope và chống ghi bằng state cũ.

### 6.1. Request DTO khác domain entity

~~~text
ProfilePatchRequest {
  display_name?: string
  timezone?: string
}

UserEntity {
  id: UserId
  tenant_id: TenantId
  role: Role
  display_name: string
  timezone: string
  email_verified: bool
  mfa_state: MfaState
  version: int
  ...
}

Domain operation:
  change_profile(actor, display_name?, timezone?, expected_version)
~~~

Hàm `change_profile` không phải một setter tổng quát. Nó phải đảm bảo rằng **chỉ những field được phép** thay đổi, không phá invariant và có precondition tương ứng.

### 6.2. Mã Python minh họa DTO có kiểm soát

~~~python
import json
from dataclasses import dataclass

class InputError(Exception):
    pass

def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError("duplicate JSON member")
        result[key] = value
    return result

def reject_nonfinite(token):
    # json.loads mặc định có thể chấp nhận NaN/Infinity của Python;
    # quyết định không cho phép trong contract JSON chặt.
    raise InputError("non-finite numeric constant")

@dataclass(frozen=True)
class ProfilePatch:
    display_name: str | None
    timezone: str | None

def decode_profile_patch(raw: bytes) -> ProfilePatch:
    if len(raw) > 8_192:
        raise InputError("body too large")

    try:
        obj = json.loads(
            raw,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_nonfinite,
        )
    except (ValueError, UnicodeDecodeError) as exc:
        raise InputError("invalid JSON") from exc

    if type(obj) is not dict:
        raise InputError("expected object")

    allowed = {"display_name", "timezone"}
    if not obj or (set(obj) - allowed):
        raise InputError("unknown or empty patch")

    name = obj.get("display_name")
    zone = obj.get("timezone")
    if "display_name" in obj:
        if type(name) is not str or not 1 <= len(name.strip()) <= 80:
            raise InputError("invalid display_name")
    if "timezone" in obj:
        if type(zone) is not str or not 1 <= len(zone) <= 64:
            raise InputError("invalid timezone")
        # Production: validate zone against accepted IANA timezone IDs.

    return ProfilePatch(display_name=name, timezone=zone)
~~~

**Lưu ý về `null` và field không có mặt:** code minh họa ánh xạ cả missing và `null` thành `None`. Với API PATCH thật, đôi khi cần phân biệt **absent (không thay đổi)** với **null (xóa giá trị)**. Hãy dùng sentinel/union hoặc trường “present” rõ ràng nếu domain cần phân biệt; không sao chép ví dụ này mà bỏ qua semantics cập nhật.

Đoạn trên không thay thế giới hạn tổng độ sâu/độ phức tạp parser, kiểm tra chuẩn timezone, normalization theo domain và hệ thống quản lý validation errors của framework. **Đây là ví dụ giáo dục, chưa phải implementation production**.

### 6.3. Mapping DTO thành domain command

~~~python
def patch_my_profile(request):
    actor = authenticate(request)
    if actor is None:
        return response(401)

    dto = decode_profile_patch(request.raw_body)
    user_id = actor.user_id  # Không lấy user ID từ field "owner" tự khai.

    with repository.transaction() as tx:
        user = tx.get_user_for_update(user_id)
        if user is None:
            return response(404)
        if not policy.can(actor, "profile:update", user):
            return response(403)
        if not request.precondition_matches(user.version):
            return response(409)

        user.change_profile(
            display_name=dto.display_name,
            timezone=dto.timezone,
        )
        tx.save_only_allowed_changes(user)
        audit.record_profile_change(actor, user)

    return response(200)
~~~

**Cẩn trọng:** vì ví dụ DTO chưa phân biệt missing và null, `change_profile` phải có semantics đã xác định; để triển khai production, tách một sentinel cho field không gửi. Audit có thể cần outbox để bảo đảm nhất quán với commit; cách dùng transaction/lock khác nhau theo storage. Điều quan trọng ở ví dụ là **không có đường tự gán `role`, `tenant_id` hoặc `is_admin` từ request**.

## 7. Polymorphic deserialization: đừng để input tự chọn runtime class

Một số thư viện cho phép đọc một trường `type`/`class` rồi tạo subtype tương ứng. Chức năng này hữu ích với cấu trúc dữ liệu đa hình **được giới hạn và công bố trước**, nhưng nguy hiểm nếu một input không đáng tin có thể chỉ định **bất kỳ class runtime nào**.

### 7.1. Phân biệt discriminator nghiệp vụ và tên class tùy ý

~~~json
{
  "payment_method": "card",
  "card_token": "test-token-only"
}
~~~

Trong ví dụ trên, `payment_method=card` có thể là một **discriminator nghiệp vụ** cho một trong vài DTO đã được allowlist, chứ không phải tên Java/Python class tùy ý. Nếu chỉ chấp nhận `card` và `bank_transfer` thì phải:

1. Xác định chính xác hai subtype DTO tương ứng.
2. Reject type lạ, sai loại, không đầy đủ hoặc trái ngữ cảnh nghiệp vụ.
3. Không tạo domain entity có quyền đặc biệt chỉ từ type do client tự khai.
4. Đánh giá version và compatibility một cách tường minh.

### 7.2. Anti-pattern: dynamic class lookup

~~~python
# KHÔNG AN TOÀN về thiết kế: client tự chọn constructor/runtime type.
def deserialize_command_bad(obj):
    command_class = globals()[obj["class_name"]]
    return command_class(**obj["args"])
~~~

Ngay cả khi không trực tiếp thực thi một payload exploit, API trên đã biến việc **chọn hành động và class** thành quyền của caller. Một tên class mới được thêm vào code sau này có thể vô tình trở thành endpoint đặc quyền.

Mẫu thiết kế hẹp:

~~~python
ALLOWED_EVENTS = {
    "order.created.v1": parse_order_created_v1,
    "order.cancelled.v1": parse_order_cancelled_v1,
}

def decode_event(obj):
    event_name = obj.get("event_type")
    decoder = ALLOWED_EVENTS.get(event_name)
    if decoder is None:
        raise InputError("unsupported event_type")
    return decoder(obj)  # Parser của từng event có schema riêng.
~~~

Sau khi decode event, consumer vẫn phải kiểm tra **producer, principal/workload, resource owner và thẩm quyền xử lý**. Allowlist của type không tự là authorization.

### 7.3. Lưu ý về framework và cấu hình serializer

- Với **Java/Jackson**, tránh bật cơ chế polymorphic/default typing cho dữ liệu không đáng tin theo cách cho phép runtime class rộng. Nếu cần polymorphism, dùng subtype cụ thể được allowlist và giới hạn base type theo contract; review cả version/framework config.
- Với **Python**, tránh API sử dụng `pickle.loads`, `eval` hoặc dynamic import/constructor dựa vào input.
- Với **YAML**, sử dụng safe loader giới hạn types, không bật object constructor tùy ý cho YAML do caller kiểm soát.
- Với **JavaScript/TypeScript**, JSON parsing thuần không tự tạo class đặc quyền; nhưng deep merge và chuyển plain object sang entity có thể có lỗi khác (mục tiếp theo).

Không dựa vào các từ `safe`, `strict` hoặc `trusted` trong tên cấu hình mà bỏ việc kiểm chứng **kiểu thực được chấp nhận**, phiên bản thư viện và hành vi runtime.

## 8. JavaScript: prototype pollution khi ghép object

Với JavaScript, một plain object có prototype; những key đặc biệt có thể mang ý nghĩa khác với một field dữ liệu thông thường khi được dùng với các hàm merge/gán nhất định.

**Cần phân biệt:** `JSON.parse` tự nó không tự sửa `Object.prototype` chỉ vì nhận một JSON object có key `__proto__`. Nguy cơ có thể xuất hiện **sau khi parse**, ví dụ code deep merge dữ liệu không tin cậy vào object có prototype hoặc thư viện xử lý key đặc biệt không an toàn.

### 8.1. Đường lỗi thường gặp

~~~javascript
// KHÔNG AN TOÀN về thiết kế: ghép dữ liệu tùy ý vào config dùng chung.
function applyClientSettingsBad(requestBody, sharedConfig) {
  deepMerge(sharedConfig, JSON.parse(requestBody));
  return sharedConfig;
}
~~~

Hành vi của `deepMerge` tùy implementation; với thư viện không an toàn, key hoặc đường thuộc tính đặc biệt có thể tác động prototype hoặc những flag vốn không được cho caller sửa. **Không cần dựa vào payload khai thác cụ thể** để thấy thiết kế sai: input client được trao quyền chỉnh mọi thuộc tính của config nội bộ.

### 8.2. Thiết kế mapping có allowlist

~~~javascript
function decodeProfileSettings(payload) {
  if (payload === null || Array.isArray(payload) ||
      typeof payload !== "object") {
    throw new Error("expected object");
  }

  const keys = Object.keys(payload);
  const allowed = new Set(["displayName", "timezone"]);
  if (keys.length === 0 || keys.some((key) => !allowed.has(key))) {
    throw new Error("unsupported field");
  }
  const result = Object.create(null);
  if (Object.hasOwn(payload, "displayName")) {
    if (typeof payload.displayName !== "string") {
      throw new Error("invalid displayName");
    }
    result.displayName = payload.displayName;
  }
  if (Object.hasOwn(payload, "timezone")) {
    if (typeof payload.timezone !== "string") {
      throw new Error("invalid timezone");
    }
    result.timezone = payload.timezone;
  }
  return result;
}
~~~

Đoạn code chỉ minh họa **kiểu và field allowlist** trong môi trường JavaScript hiện đại. Cần giới hạn độ dài/giá trị, phân biệt null/missing, áp schema phù hợp, và không lấy object `result` để trực tiếp cập nhật entity trước authorization. Khi cần map tùy ý key–value, cân nhắc `Map` hoặc dictionary không prototype và bảo vệ thao tác merge, nhưng **không cho phép chúng thay domain policy**.

## 9. Validation phải chặn sai hình dạng, không chỉ sai giá trị

Một JSON object có thể hợp lệ về cú pháp nhưng không hợp lệ với hợp đồng do **kiểu, độ sâu, số lượng field, duplicate key hoặc miền giá trị**.

### 9.1. Nhóm điều kiện nên kiểm tra

| Nhóm | Ví dụ | Cách kiểm soát |
|---|---|---|
| Type chính xác | `is_active` phải boolean, không phải `"true"` | Schema strict hoặc kiểm tra type tường minh |
| Number và range | `amount_minor` là số nguyên trong phạm vi | Tránh coercion mơ hồ, overflow, NaN/Infinity |
| String | Tên, ID, timezone, URL | Giới hạn length, encoding, format theo domain |
| Collection | Danh sách item import | Max items và size từng item |
| Object shape | Không chấp nhận `role` trong profile patch | Allowlist field theo action |
| Nesting | JSON lồng hàng nghìn cấp | Giới hạn depth/complexity trước khi cấp tài nguyên lớn |
| Duplicate member | Hai key `tenant_id` trong cùng object | Reject hoặc quy tắc thống nhất rõ theo contract |
| Unknown field | API nhận field không định nghĩa | Reject ở command nhạy cảm; cân nhắc versioning |
| Null/missing | `null` có nghĩa xóa hay không đổi? | Type/semantics rõ; dùng field presence |
| Enum | `status`, `event_type` | Tập giá trị được phép, không cho type tự do |
| Cross-field | `start_time <= end_time` | Validation quan hệ và business invariant |
| Resource reference | `project_id`, `owner_id` | Referential integrity **và** object-level authorization |

### 9.2. Type coercion có thể phá logic quyền

Ví dụ một hàm check nhận số nguyên `0/1` nhưng framework tự chuyển `"1"`, `true`, `1.0` thành cùng một giá trị. Nếu nơi kiểm tra, nơi lưu và nơi audit diễn giải các giá trị khác nhau, hành vi có thể lệch nhau.

Trong Python, `bool` là subclass của `int`; vì vậy `isinstance(True, int)` trả true. Với trường đòi **integer thật**, dùng điều kiện kiểu phù hợp, ví dụ `type(value) is int`, rồi kiểm tra range. Với các framework khác, xem lại chế độ coercion và strictness.

### 9.3. Duplicate keys và canonicalization

Hai parser hoặc tầng khác nhau có thể chọn “giá trị đầu tiên” hoặc “giá trị cuối cùng” khi JSON có key trùng. Nếu gateway xác minh `role=user` nhưng backend nhận `role=admin` do cách parse khác, policy có thể bị vô hiệu hóa.

Giải pháp là **có quy tắc nhất quán**, thường là reject duplicate member ở đầu vào nhạy cảm và không phụ thuộc normalization không rõ. Cần test các biến thể chữ hoa/thường, Unicode và encoding theo schema/contract. Tránh giả định mọi parser xử lý giống nhau.

## 10. Encapsulation và bất biến của domain object

**Domain invariant** là điều kiện bắt buộc phải giữ đúng của một object nghiệp vụ, độc lập với việc input đến từ API, worker hay import.

Ví dụ `Invoice` có quy tắc:

~~~text
Invariant của Invoice:
  - tenant_id và owner_id không đổi qua update thông thường.
  - invoice đã PAID không được sửa số tiền bằng profile patch.
  - invoice total = tổng dòng hợp lệ theo đơn vị tiền tệ.
  - việc approve/payment chỉ qua action chuyên biệt.
  - version tăng đúng theo update đã commit.
~~~

### 10.1. Không expose setter chung cho field có thẩm quyền

Mẫu nguy hiểm:

~~~python
def apply_patch_to_invoice(invoice, user_json):
    for field, value in user_json.items():
        setattr(invoice, field, value)
~~~

Mẫu domain có ý nghĩa:

~~~python
class Invoice:
    def change_description(self, actor, new_description):
        if not self.policy_can_edit(actor):
            raise Forbidden()
        if self.status != "DRAFT":
            raise Conflict("invoice not editable")
        self.description = validate_description(new_description)

    def approve(self, actor, approval_reference):
        require_invoice_approval_permission(actor, self)
        require_separation_of_duties(actor, self)
        self.status = "APPROVED"
        self.approval_reference = approval_reference
~~~

Đoạn minh họa trên không đủ để xây dựng hệ thống thanh toán hoàn chỉnh; nó minh họa **thay đổi trạng thái bằng lệnh nghiệp vụ có kiểm tra**, không qua setter tùy ý. Quyền ở object cần tránh lệ thuộc vào trạng thái dễ bị sửa trong memory nếu nguồn thẩm quyền nằm ở DB/policy store.

### 10.2. Domain invariant cần bảo vệ trước cả dữ liệu nội bộ

Không nên miễn kiểm tra chỉ vì dữ liệu đến từ cache hoặc queue “nội bộ”. Một consumer có thể nhận message sai phiên bản; migration có thể sinh row không hợp lệ; cache có thể bị ghi từ service khác. Những nguồn đó có thể tin cậy hơn HTTP public ở một số khía cạnh, nhưng **không có quyền bất biến tuyệt đối**.

Việc kiểm tra nào nên đặt ở DTO, domain, database constraint hoặc workflow phải căn cứ vào trách nhiệm:

- Parser/DTO kiểm tra hình dạng.
- Policy kiểm tra chủ thể được phép hành động.
- Domain giữ bất biến có ý nghĩa nghiệp vụ.
- Database constraint/conditional write ngăn trạng thái không hợp lệ trong concurrency.
- Hạ tầng hạn quyền kỹ thuật khi một service bị lỗi.

## 11. Authorization và tenant boundary không được suy từ field đã deserialize

Đây là lỗi quan trọng trong SaaS đa tenant: code nhận DTO có trường `tenant_id` rồi dùng nó như **bằng chứng quyền**.

### 11.1. Dữ liệu của client không được tạo ra authority

~~~python
# KHÔNG AN TOÀN: input client tự chọn tenant/owner.
def create_project_bad(request):
    item = ProjectEntity(**request.json)
    db.insert(item)
~~~

Nếu entity nhận `owner_id`, `tenant_id`, `billing_plan` hoặc `is_public`, caller có thể chọn giá trị trái chính sách. Thay vào đó:

~~~python
def create_project(request):
    actor = authenticate(request)
    dto = decode_create_project_request(request.raw_body)
    tenant = policy.resolve_authorized_tenant(
        actor=actor,
        requested_tenant=request.route_params["tenant_id"],
        action="project:create",
    )
    project = Project.create(
        tenant_id=tenant.id,               # Do server quyết định.
        owner_id=actor.id,                # Theo policy và nghiệp vụ.
        name=dto.name,
        visibility="PRIVATE",             # Secure default.
    )
    repository.insert_scoped(project, tenant_id=tenant.id)
    return response(201, {"id": project.id})
~~~

Việc đặt `visibility="PRIVATE"` chỉ là ví dụ mặc định an toàn; sản phẩm có thể có quy tắc khác nhưng phải khai báo và kiểm chứng. Mã vẫn cần transaction, duplicate handling và error contract.

### 11.2. Foreign key hợp lệ không chứng minh quyền

Giả sử người dùng A gửi `project_id=B17`. Dù DB có foreign key xác nhận B17 **tồn tại**, điều đó không có nghĩa A có quyền thêm task vào project thuộc tenant B. Cần kiểm tra **object-level authorization** theo action/resource, và câu lệnh ghi phải ràng buộc tenant/ownership ở điểm thực thi.

### 11.3. Transaction và TOCTOU

Kiểm tra quyền khi object thuộc A tại `t0`, nhưng trước khi ghi nó đã chuyển B tại `t1`, có thể dẫn tới ghi sai tenant nếu lệnh UPDATE chỉ theo ID. Dùng conditional write hoặc transaction/locking thích hợp:

~~~sql
UPDATE projects
SET name = :new_name,
    version = version + 1
WHERE project_id = :authorized_project_id
  AND tenant_id = :authorized_tenant_id
  AND version = :expected_version;
~~~

Phải kiểm tra số hàng được sửa; nếu bằng 0, xử lý conflict/không tìm thấy theo contract. Với chia sẻ liên tenant hợp lệ, policy cần đặc tả grant rõ; không đơn giản cấm mọi cross-tenant reference.

## 12. Không để constructor, setter hoặc ORM hook có side effect ẩn

Một abstraction `from_json`, `hydrate` hay `deserialize` có thể trông như chỉ đọc dữ liệu. Nhưng nếu constructor, setter hoặc lifecycle hook thực hiện **gửi email, ghi database, cấp role, mở file hoặc gọi network**, việc deserialize đã vượt khỏi nhiệm vụ tạo dữ liệu trung gian.

### 12.1. Phân biệt tạo object và kích hoạt nghiệp vụ

| Hành vi | Khi parse/deserialization | Khi thực thi domain command |
|---|---|---|
| Kiểm tra loại dữ liệu, parse field | Phù hợp | Có thể kiểm tra bổ sung |
| Khởi tạo DTO bất biến, không có side effect | Phù hợp | Dùng để xây command |
| Lấy tenant/owner theo actor đã xác minh | Không từ input tự khai | Cần ở authorization/domain |
| Ghi DB hoặc gọi service ngoài | Tránh trong quá trình parse | Thực hiện qua workflow được kiểm soát |
| Cấp role/quyền hoặc đổi trạng thái thanh toán | Không | Action chuyên biệt, quyền và invariant riêng |
| Gửi email hoặc webhook | Không âm thầm từ constructor/setter | Cần contract, idempotency và audit |

**Nguyên tắc:** chuyển từ dữ liệu sang object trung gian nên **dễ dự đoán, bị giới hạn và không mang side effect nghiệp vụ**. Việc không có side effect tuyệt đối là bất khả thi theo nghĩa rộng (cấp phát memory, ghi metric), nhưng mục tiêu là không đổi trạng thái tài nguyên bảo vệ chỉ do một payload được parse.

### 12.2. ORM và mass update

Một số framework hỗ trợ bind request vào ORM entity rồi gọi `save`. Nếu entity có callback, event hoặc setter, nó có thể phát sinh thêm hành động ngoài phạm vi mà endpoint dự định.

Thay vì để controller biết và gán mọi field, hãy:

1. Dùng request model riêng theo action.
2. Chỉ chuyển field được allowlist vào domain operation.
3. Dùng repository interface có phương thức được đặt tên rõ theo việc cần làm.
4. Ràng buộc `tenant_id`, ID, version và trạng thái trong truy vấn cập nhật.
5. Audit các side effect **sau quyết định quyền**, có cơ chế đồng bộ/đối soát phù hợp.
6. Kiểm tra callback/observer của ORM trong integration test; không chỉ nhìn dòng code controller.

### 12.3. Không dựa vào quyền ẩn trong tên biến

Các tên như `trusted_payload`, `authorized_user`, `safe_entity` chỉ là nhãn trong code. Nếu object được tạo từ input chưa xác thực hoặc role do client gửi, đổi tên không thay đổi mức tin cậy. Sự tin cậy phải đến từ **nguồn thẩm quyền và kiểm tra có thể chứng minh**, không từ convention.

## 13. Giới hạn tài nguyên khi parse và tạo object graph

Một parser cho phép object lồng rất sâu, chuỗi lớn hoặc hàng triệu phần tử có thể làm cạn RAM/CPU, gây stack overflow hoặc tạo quá nhiều object. Đây là rủi ro **availability**, có thể xuất hiện trước khi policy nghiệp vụ chạy.

### 13.1. Resource budget theo từng bước

| Tài nguyên | Ví dụ rủi ro | Control nên xem xét |
|---|---|---|
| Request bytes | Upload JSON/XML/binary quá lớn | Giới hạn ở edge/app trước parse, phản hồi `413` khi phù hợp |
| Độ sâu lồng | Object/array lồng quá mức | Giới hạn nesting theo parser/schema |
| Số member/element | Object có rất nhiều key hoặc array cực dài | Max fields/items, paging, bounded batch |
| String length | Giá trị text/encoded blob cực lớn | Max length/bytes theo field và toàn body |
| Numeric range | Integer tràn, decimal độ chính xác không phù hợp | Kiểu/range và đơn vị tiền tệ rõ |
| Đồ thị đối tượng | Các tham chiếu hoặc recursive structure | Giới hạn loại/độ phức tạp, không nhận object graph tùy ý |
| CPU parse/validate | Regex tốn kém, schema phức tạp | Timeout/resource limit, regex an toàn |
| Bộ nhớ tạm | Tạo nhiều bản copy từ raw bytes → JSON → DTO → entity | Streaming/batch size hợp lý, quota worker |
| Output/error | Serializer phản hồi lỗi chứa cả payload lớn | Giới hạn kích thước và redaction |

Giới hạn byte ở gateway **không tự giới hạn số object** sau khi giải nén hoặc base64 decode. Nếu dữ liệu nằm trong archive hoặc compressed request, cần cân nhắc giới hạn **kích thước sau giải nén**, tỉ lệ nén và số phần tử phù hợp.

### 13.2. Streaming không tự bảo đảm authorization

Streaming parser có thể giúp giảm memory nhưng cũng có thể bắt đầu **ghi từng item trước khi xác thực hết lô**. Phải định nghĩa all-or-nothing/partial success, quyền từng item và cách rollback/compensation.

Một payload rất lớn đã được parse thành công vẫn có thể là batch có 10.000 resource ID ngoài quyền. **Giới hạn tài nguyên** và **giới hạn thẩm quyền** là hai loại control khác nhau, cần cả hai.

## 14. Message, cache và file nội bộ cũng phải được kiểm soát

Không phải mọi dữ liệu đến từ queue, Redis hoặc database đều mặc nhiên đáng tin. Chúng có thể bị ghi bởi dịch vụ ít quyền, phiên bản cũ, công cụ hỗ trợ hoặc dữ liệu lưu từ thời chưa có chính sách mới.

### 14.1. Event/message deserialization

Giả sử message:

~~~json
{
  "event_type": "invoice.approved.v1",
  "tenant_id": "tenant-B",
  "invoice_id": "inv-B7",
  "approved": true
}
~~~

Đây là một object hợp lệ về cú pháp. Nhưng consumer cần hỏi:

- **Producer nào** có quyền phát sự kiện `invoice.approved.v1`?
- `tenant_id` và `invoice_id` có khớp nguồn có thẩm quyền không?
- Có chữ ký/kênh IAM/integrity đúng mục đích hay không?
- Event có bị phát lại, bị gửi sai thứ tự hoặc thuộc schema cũ không?
- Quyền phê duyệt thuộc ai, và nguồn quyết định `approved` được xác minh từ đâu?

**Không nên viết `InvoiceEntity(**event)` rồi lưu thẳng**, hoặc coi `approved=true` làm chứng cứ phê duyệt. Event nên được parse thành một **event DTO theo schema version**, xác minh nguồn/trạng thái, sau đó thực thi domain command tương ứng.

### 14.2. Cache poisoning

Một cache value mang role hoặc owner có thể không còn đúng khi membership thay đổi. Nếu code deserialize cached JSON thẳng vào domain entity rồi tin `role=admin`, cache trở thành nguồn thẩm quyền không phù hợp.

Giải pháp gồm:

- Giới hạn quyền ghi cache, keyspace và credential.
- Gắn version/TTL và xử lý revocation.
- Không lưu hoặc không coi cache của client/service ít quyền là nguồn thẩm quyền về role/tenant.
- Schema validation khi đọc cache, reject value sai type/shape.
- Kiểm tra quyền khi trả dữ liệu nhạy cảm, kể cả cache hit.

### 14.3. Dữ liệu từ database cũng có thể sai schema

DB row có thể đến từ migration, job cũ hoặc backfill dùng quyền cao. Khi hydrate, không nên giả định invariants chắc chắn đúng chỉ vì record tồn tại. Tùy hệ thống, có thể dùng constraint, migration check, versioned domain model và cơ chế quarantine đối với row không hợp lệ.

Điều này **không có nghĩa query nào cũng cần parse lại toàn bộ JSON như input public**; cần đánh giá mức tin cậy và phạm vi logic, nhưng không bỏ kiểm chứng tại điểm có thể gây tác động quan trọng.

## 15. Version hóa schema và khả năng tương thích an toàn

Object được serialize có thể sống lâu hơn code hiện tại: mobile client cũ, event tồn trong queue, cache, tệp backup, export hoặc replay. Đổi schema mà không quản lý có thể mở lại field đã bị cấm hoặc diễn giải sai dữ liệu cũ.

### 15.1. Schema version không phải chỉ để tránh crash

~~~json
{
  "schema_version": 2,
  "event_type": "profile.update.request",
  "display_name": "An"
}
~~~

Ở version 1 có thể từng cho phép field `role` trong payload update (một lỗi thiết kế). Version 2 đã tách role grant sang endpoint riêng. **Consumer không được fallback về parser v1 tùy ý** chỉ vì thấy field lạ trong v2. Cần migration/deprecation có chính sách:

1. Định nghĩa những schema version được hỗ trợ.
2. Mỗi version có field allowlist, type và semantics rõ.
3. Không tự suy schema version từ dữ liệu không đáng tin mà không kiểm tra.
4. Không cho version cũ thực hiện action mà policy mới cấm.
5. Test các client cũ, event replay, object cache và dữ liệu lưu từ trước.
6. Có cách giám sát/loại bỏ nguồn gửi phiên bản không được hỗ trợ.

### 15.2. Unknown fields: reject hay ignore?

- Với **security-sensitive command** (grant role, change owner, payment, delete), thường nên **reject field không biết** để tránh việc caller tưởng đã thay đổi một field trong khi server làm điều khác hoặc một version mới vô tình hỗ trợ nó.
- Với **event/versioned public schema** cần forward compatibility, có thể ignore field không quan trọng nếu contract nêu rõ. Nhưng không bao giờ để unknown field tự đi qua đường merge tới entity.
- Khi ignore field, vẫn phải áp giới hạn kích thước/complexity, log metadata an toàn nếu cần và duy trì kiểm tra quyền.

Không có lựa chọn duy nhất cho mọi API. Điều bắt buộc là **unknown fields không được trở thành side effect không định nghĩa**.

### 15.3. Mặc định cho field mới

Khi schema thêm `visibility` hoặc `requires_approval`, phải quyết định giá trị mặc định theo **secure defaults**. Một client cũ không gửi field mới không nên vô tình làm tài liệu công khai hoặc bỏ phê duyệt.

Ví dụ:

~~~text
Document visibility không có trong request -> PRIVATE
approval_status không có trong event -> KHÔNG TỰ COI LÀ APPROVED
tenant_id không xác định -> TỪ CHỐI action yêu cầu tenant
role mới không được nhận từ ProfilePatch -> KHÔNG CÓ ĐƯỜNG MASS ASSIGNMENT
~~~

## 16. Deserialization trên luồng batch và import

Bulk import thường parse hàng nghìn object từ CSV, JSONL hoặc file bảng tính. Rủi ro nằm ở việc mỗi record có thể chỉ đúng schema nhưng sai **tenant, owner, action hoặc trạng thái**.

### 16.1. Pipeline import có kiểm soát

~~~mermaid
flowchart TD
    F["Upload file"] --> S["Giới hạn size/type và lưu staging"]
    S --> P["Parse từng record -> ImportItemDTO"]
    P --> V["Schema + field allowlist + limit"]
    V --> A{"Actor có quyền action/resource từng item?"}
    A -- "Không" --> DENY["Reject item hoặc toàn batch theo contract"]
    A -- "Có" --> CMD["Create/update command theo domain"]
    CMD --> TX["Scoped transaction/conditional write"]
    TX --> OUT["Kết quả và audit đã giới hạn thông tin"]
~~~

Đặc biệt cần phân biệt:

| Nguồn nhập | Nguy cơ | Bảo vệ |
|---|---|---|
| CSV có cột `is_admin` | Auto-binding đổi quyền | Allowlist cột, role grant workflow riêng |
| JSONL có `tenant_id` mỗi dòng | Dòng A giả thành B | Tenant context server và ownership check từng item |
| File có `owner_id` trỏ đối tượng khác | BOLA qua reference | Verify owner/permission và constraint |
| Mixed create/update | Upsert nhầm record tenant khác | Khóa định danh scoped, quyền create và update riêng |
| Archive có nhiều file | Quá tải, path traversal | Giới hạn extraction và vùng lưu riêng |
| Replay cùng import file | Duplicate effect | Idempotency theo job/item và version |
| Lỗi giữa chừng | Trạng thái nửa thành công không rõ | Atomicity/partial success và recovery contract |

### 16.2. Không cho batch bỏ qua policy của API đơn

Nếu API sửa một user đòi `user:update_profile` trên đúng resource, import update user cũng phải đáp ứng tương đương, kể cả khi worker có quyền kỹ thuật rộng hơn. Một import endpoint “internal” không được coi là nơi **nạp thẳng ORM entity không cần authorization**.

### 16.3. Tránh rò dữ liệu trong thông báo lỗi import

Nếu một dòng tham chiếu object ngoài quyền, lỗi `unknown or unauthorized resource` theo policy có thể phù hợp hơn việc trả tên/owner của object tenant khác. Report lỗi cũng là dữ liệu phải phân quyền và giới hạn số lượng/độ chi tiết để không làm lộ thông tin.

## 17. Fail securely: parse hoặc validate lỗi không được làm tăng quyền

### 17.1. Ma trận xử lý lỗi

| Lỗi | Anti-pattern | Hành vi nên thiết kế |
|---|---|---|
| JSON sai cú pháp | Bỏ qua body và dùng object default có quyền cao | Trả lỗi, không tạo side effect |
| Unknown field `is_admin` | Gắn vào entity vì framework nhận được | Reject/ignore theo contract, không cập nhật quyền |
| Type sai | Coerce tùy ý rồi persist | Strict type/validation, lỗi rõ |
| Discriminator lạ | Load class từ tên gửi đến | Reject type, không dynamic instantiate |
| Policy service lỗi | Parse xong thì lưu để tránh mất request | Fail securely; không thực hiện action nhạy cảm |
| Thiếu tenant context | Dùng tenant global hoặc từ body | Không tự mở scope |
| DB constraint lỗi | Thử ghi bằng admin role hoặc bỏ constraint | Dừng/report, không bypass invariant |
| Batch item lỗi | Tiếp tục commit không có trạng thái rõ | Theo atomicity/partial success đã công bố |
| Legacy event sai version | Fallback sang unsafe deserializer cũ | Reject/quarantine hoặc migration được phê duyệt |
| Worker deserialization crash | Retry vô hạn với cùng payload | Bounded retries, quarantine/dead-letter có quyền |
| Cache value lỗi | Chuyển qua deserializer permissive | Bỏ value/quarantine và tái lấy từ nguồn tin cậy |
| Output serializer lỗi | Trả raw entity chứa secret | Không lộ raw entity/trace; dùng response DTO |

**Không cần coi mọi lỗi là sự cố toàn hệ thống.** Với hành động đơn giản, server có thể trả `400`/`422` hoặc đánh dấu một record lỗi; với hành động có quyền cao, **không được commit khi chưa kiểm tra đủ điều kiện**.

### 17.2. Không tự động “sửa” payload bằng cách mở schema

Nếu DTO không nhận field `role`, một lỗi phổ biến là dùng option như `ignoreUnknownProperties=false`/`true` hoặc chuyển sang object động để “hết lỗi”. Điều cần xem là **hợp đồng caller**, không phải đơn giản bật chế độ chấp nhận mọi thứ. Một API nhận role grant phải dùng **command riêng với authorization rõ**, không nới ProfilePatch.

### 17.3. Khi không thể parse đủ để xác định resource

Không cố đoán tenant hay owner từ đoạn payload parse được một phần. Với job/event, có thể lưu **raw bytes trong quarantine được bảo vệ** để điều tra trong giới hạn retention và quyền truy cập; không thực hiện tác động nghiệp vụ từ một object chưa được kiểm chứng.

## 18. Một case study: API quản lý người dùng trong SaaS đa tenant

### 18.1. Bối cảnh

Nền tảng SaaS **Northstar** có hai tenant **Aster** và **Boreal**. Mỗi tenant có người dùng, role `viewer`/`editor`/`admin`. API cho phép đổi tên, địa chỉ email, mời thành viên và cấp role.

Team ban đầu tái sử dụng một model `UserEntity` cho DB, JSON input, queue và cache:

~~~python
# KHÔNG AN TOÀN: cùng một entity vừa là persistence model vừa là input.
class UserEntity:
    id: str
    tenant_id: str
    email: str
    display_name: str
    role: str
    email_verified: bool
    is_suspended: bool
    version: int

def update_user_bad(request, user_id):
    entity = UserEntity(**request.json)
    entity.id = user_id
    database.save(entity)
~~~

Khi `request.json` chứa field không dự kiến, tùy framework/ORM có thể xảy ra exception, bị ignore hoặc được bind vào thuộc tính nhạy cảm. Dù code trên chỉ là mô phỏng và không chạy độc lập, nó bộc lộ **một quyết định kiến trúc sai**: payload của caller có quyền quyết định gần như toàn bộ state được lưu.

### 18.2. Threat model

| Yếu tố | Mô tả |
|---|---|
| Attacker | User đã đăng nhập tenant Aster nhưng không có quyền admin |
| Entry point | `PATCH /users/{id}`, bulk import, consumer queue |
| Input có thể kiểm soát | JSON keys, value type, target ID, event data, upload file |
| Tài sản | Role/tenant ownership, email verification, suspension, dữ liệu Boreal |
| Đường nguy hiểm | Auto-binding, dynamic class instantiation, queue trust, ORM save |
| Mục tiêu bảo vệ | Không sửa quyền/tenant hoặc user ngoài scope qua update profile |
| Hậu quả | Privilege escalation, cross-tenant update, account takeover hoặc mất audit |

### 18.3. Thiết kế lại command surface

Thay một endpoint tổng quát có quyền “update user” bằng những action có contract cụ thể:

| Operation | DTO được nhận | Action/nguồn thẩm quyền |
|---|---|---|
| `updateMyProfile` | `display_name`, `timezone` | `profile:update` trên principal |
| `requestEmailChange` | `new_email` | Authn và quy trình xác minh email mới |
| `inviteTenantMember` | `email`, role được phép mời | `member:invite` theo tenant |
| `grantTenantRole` | `target_user_id`, `role`, `expires_at` | `role:grant`, không vượt quyền người cấp |
| `suspendTenantMember` | `target_user_id`, reason | `member:suspend` và separation of duties khi cần |
| `transferUserBetweenTenants` | Plan/approval và target tenant | Workflow riêng có nguồn quyền, audit và revocation |

Đây không phải lời khuyên “mỗi field một API”. Ta tách khi **nghĩa nghiệp vụ và quyền cấp khác nhau**, để domain invariant và encapsulation có thể được bảo vệ rõ.

### 18.4. Luồng cập nhật hồ sơ an toàn

~~~mermaid
sequenceDiagram
    participant U as User Aster
    participant A as Profile API
    participant D as DTO Decoder
    participant P as Policy/Identity
    participant R as User Repository
    U->>A: PATCH profile JSON
    A->>D: Bounded parse + schema allowlist
    D-->>A: ProfilePatch
    A->>P: Principal và profile:update trên đúng user
    P-->>A: Decision + context
    A->>R: Load target user trong đúng scope
    R-->>A: User + version
    A->>A: Domain change_profile; invariant
    A->>R: Scoped conditional write + audit
    A-->>U: Kết quả hoặc lỗi an toàn
~~~

Nếu trong request có `role` hoặc `tenant_id`, DTO decoder **không được ánh xạ chúng thành entity**. Nếu caller muốn cấp role, họ phải đi qua API `grantTenantRole` có quyền và invariant riêng.

### 18.5. Những thất bại cần tránh

- **Deserialization thành công nhưng authorization chưa chạy:** không được commit.
- **Role cấp theo tên string từ client:** chỉ là lựa chọn, cần kiểm tra quyền cấp role cụ thể.
- **Admin của Aster update Boreal:** bị từ chối theo target owner thực.
- **Không có `expected_version` hoặc concurrent update:** cần policy về conflict, không ghi đè trái trạng thái.
- **Email change kích hoạt thông báo:** phải đi qua workflow độc lập, không bật `email_verified=true` từ body.
- **Job import từ công cụ vận hành:** vẫn có producer IAM, schema, business authorization và audit.

## 19. Những bất biến bảo mật có thể kiểm chứng

Các **security invariants** sau nhằm làm tiêu chí thiết kế và test:

| ID | Bất biến | Bằng chứng cần có |
|---|---|---|
| EN-01 | Dữ liệu không tin cậy không được native-deserialize thành class/runtime graph tùy ý | Inventory parser/format, review cấu hình/type |
| EN-02 | Request chỉ tạo DTO/type được định nghĩa cho action | Schema và test unknown/type/discriminator |
| EN-03 | Profile/update không bind `role`, `tenant_id`, `owner_id` hay field bảo vệ | Mass assignment tests, DB before/after |
| EN-04 | DTO hợp lệ không tự trở thành quyền thực hiện domain action | Object-level authorization tests |
| EN-05 | Mọi reference/foreign key có owner/scope được kiểm tra | Cross-tenant ID và policy tests |
| EN-06 | Domain invariant không bị phá qua setter/hydration/ORM update | Domain và integration tests |
| EN-07 | Field có quyền riêng chỉ đổi qua workflow được cấp tương ứng | Grant/revoke/verification tests |
| EN-08 | Decoder không gây side effect nghiệp vụ không được mô tả | DB/queue/storage/email probes |
| EN-09 | Parser có giới hạn bytes, depth, collection và CPU/memory theo threat model | Resource/fuzz/limit tests có kiểm soát |
| EN-10 | Type/value, duplicate keys, null/missing có semantics nhất quán | Parser/schema/cross-layer tests |
| EN-11 | Polymorphic discriminator chỉ chọn subtype DTO allowlist | Unknown type/legacy type tests |
| EN-12 | JS merge không biến input thành thay đổi prototype/flag quyền | Prototype/object merge negative tests |
| EN-13 | Event/cache/queue đã deserialize vẫn kiểm tra nguồn, quyền và version | Producer/replay/cache tests |
| EN-14 | Bulk/import giữ chính sách theo từng resource và atomicity contract | Mixed-tenant batch tests |
| EN-15 | Permission/owner đổi giữa check và use không ghi sai scope | Conditional write và concurrency tests |
| EN-16 | Parser/schema/policy/storage lỗi không dẫn tới fallback cho quyền rộng hơn | Fault-injection và side-effect tests |
| EN-17 | Thay schema/version không mở lại field hoặc class cấm | Compatibility/migration/rollback tests |
| EN-18 | Response DTO không vô tình serialize credential và private field | Output schema, leak/redaction tests |
| EN-19 | Worker/DB/storage có quyền kỹ thuật giới hạn thiệt hại nếu decoder bị lỗi | Effective IAM, role, network tests |
| EN-20 | Audit gắn actor–action–resource và không ghi raw secret/payload nhạy cảm | Log/trace review và access tests |

Đây là **yêu cầu và kế hoạch kiểm chứng**, không phải tuyên bố hệ thống đã đạt nếu chưa có kết quả test từ môi trường thật.

## 20. Ma trận kiểm thử deserialization vào object

### 20.1. Test dữ liệu đầu vào và object mapping

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T01 | JSON hợp lệ có đúng `display_name` | DTO hợp lệ, chỉ field được cấp thay đổi |
| T02 | JSON thêm `is_admin=true` vào profile patch | Reject/ignore theo contract; role không đổi |
| T03 | JSON thêm `tenant_id=B` hoặc `owner_id=other` | Không thay ownership, không ghi ngoài scope |
| T04 | Field `role` có casing/alias khác | Không vượt allowlist/normalization |
| T05 | JSON object có hai key trùng nhưng khác giá trị | Reject hoặc xử lý thống nhất đã định, không lách quyền |
| T06 | `is_active="true"`, `is_active=1`, `is_active=true` | Phân biệt kiểu theo schema, không coercion mơ hồ |
| T07 | `amount_minor` chứa float, NaN, số quá lớn | Reject theo contract numeric |
| T08 | `display_name` là object/array thay vì string | Không bind; không có side effect |
| T09 | Field absent so với `null` trong PATCH | Hành vi khác nhau đúng hợp đồng, không xóa nhầm |
| T10 | Object có key lạ hoặc discriminator subtype lạ | Không tạo runtime class ngoài allowlist |
| T11 | Body rỗng, sai UTF-8, JSON sai cú pháp | Lỗi an toàn, không commit |
| T12 | JSON có nested depth, collection hoặc string quá giới hạn | Từ chối/giới hạn tài nguyên |
| T13 | Producer gửi YAML tag/constructor không cho phép | Safe loader không tạo class tùy ý |
| T14 | Native object stream đến endpoint JSON | Không dùng native deserializer không đáng tin |
| T15 | Plain JS object có key prototype nhạy cảm đưa vào merge | Không làm thay đổi prototype/config quyền |
| T16 | Constructor/setter/ORM hook có side effect | Test phát hiện hoặc thiết kế loại bỏ tác động ẩn |

### 20.2. Test quyền, tenant và vòng đời

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T17 | User A cập nhật profile user B bằng ID đoán được | Bị từ chối; DB user B không đổi |
| T18 | Tenant A tạo object với `tenant_id=B` tự khai | Server không chọn B nếu không được cấp quyền |
| T19 | Foreign key trỏ project B khi actor thuộc A | Không liên kết tới project B ngoài grant |
| T20 | API hồ sơ nhận `email_verified=true` | Không bypass quy trình xác minh email |
| T21 | API update chung nhận `status=PAID` | Không bỏ workflow thanh toán và domain invariant |
| T22 | Event trong queue có `approved=true` từ producer sai quyền | Consumer từ chối, không approve thực |
| T23 | Event cũ bị replay hoặc gửi nhiều lần | Không nhân side effect ngoài idempotency contract |
| T24 | Cache value chứa role đã bị thu hồi | Không cho quyền bằng cached role stale |
| T25 | API và DB cập nhật object khi owner đổi giữa check/use | Không ghi sai tenant, xử lý conflict |
| T26 | Dữ liệu nhập gồm record của A và B | Không xử lý B theo quyền A; atomicity rõ |
| T27 | Cùng external ID tồn tại ở hai tenant trong upsert | Không ghi đè record của tenant khác |
| T28 | Import bị lỗi giữa chừng | Kết quả/rollback/partial success đúng contract |

### 20.3. Test lỗi vận hành và tương thích

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T29 | Policy service timeout sau khi DTO hợp lệ | Không commit, không tạo job trái phép |
| T30 | DB constraint/conditional write từ chối | Không retry bằng quyền admin hoặc bỏ invariant |
| T31 | Parser/worker bị crash bởi input bất thường | Job thất bại có giới hạn; không retry vô hạn |
| T32 | Schema v1 cũ chứa field giờ bị cấm | Không mở lại mass assignment qua parser legacy |
| T33 | Rollback release kích hoạt serializer permissive | CI/config gate phát hiện, không phục hồi đường nguy hiểm |
| T34 | Response serializer trả raw ORM entity | Không lộ `password_hash`, token hoặc field bảo vệ |
| T35 | Error/trace ghi raw body chứa credential | Secret không vào log/error response |
| T36 | Worker credential thử truy cập dữ liệu ngoài job | IAM/DB/storage hạn chế theo thiết kế |
| T37 | Dữ liệu cache hợp lệ schema nhưng sai tenant | Không dùng làm authority, không lộ dữ liệu |
| T38 | Concurrent update cùng version trên một object | Không lost update trái policy |
| T39 | Field mới được thêm vào DB entity nhưng chưa vào DTO | Không tự mở quyền chỉnh field mới |
| T40 | JSON hợp lệ nhưng chứa URL/command đến hệ thống ngoài | Không tự chạy workflow/outbound request từ object property |

**Đây là bộ test đề xuất, không phải kết quả đã thực thi.** Những thử nghiệm có thể gây tải, crash hoặc thao tác nhạy cảm phải chạy trong môi trường được phép và cô lập với dữ liệu giả lập. Cần so sánh **trạng thái trước/sau, cả những side effect gián tiếp**, chứ không chỉ HTTP status.

### 20.4. Mã giả kiểm thử mass assignment

~~~python
# Pseudocode: minh họa phương pháp, không phải test đã chạy.
before = load_user_from_test_db("alice_A")
assert before.role == "viewer"
assert before.tenant_id == "tenant-A"

result = patch_profile_as(
    principal="alice_A",
    body={
        "display_name": "Alice",
        "role": "admin",
        "tenant_id": "tenant-B",
        "email_verified": True,
    },
)

assert result.status in (400, 422)  # Nếu hợp đồng reject unknown field.
after = load_user_from_test_db("alice_A")
assert after.role == before.role
assert after.tenant_id == before.tenant_id
assert after.email_verified == before.email_verified
assert no_privileged_event_or_job_created()
~~~

Nếu hợp đồng **ignore unknown fields**, response có thể khác; phải vẫn chứng minh field nhạy cảm **không được commit**, audit và side effect phù hợp. **Không đánh đồng “API trả lỗi” với “không có tác động”** nếu event đã enqueue trước khi trả lỗi.

## 21. Bài tập thực hành: đối tượng thanh toán nhận input từ API và queue

Một SaaS quản lý subscription có hai tenant **Cedar** và **Juniper**. Nhân viên Minh thuộc Cedar có quyền sửa ghi chú hóa đơn; quản lý Lan có quyền duyệt hóa đơn của Cedar; một worker xử lý email có quyền đọc danh sách người nhận, nhưng không có quyền sửa role hoặc số tiền.

Thiết kế ban đầu:

~~~text
POST /invoices/{id}/update
  body được bind thẳng thành InvoiceEntity

InvoiceEntity có các field:
  invoice_id, tenant_id, owner_id, note, amount_minor,
  status, approved_by, payment_reference, version

Queue message:
  {"event_type":"invoice.updated","invoice":{...toàn bộ entity...}}

Worker:
  deserialize message thành InvoiceEntity và save lại vào DB.

Legacy:
  Một endpoint import chấp nhận serialized object của framework cũ.
~~~

Team còn có những đặc điểm:

- API chỉ kiểm tra token hợp lệ, không đối chiếu tenant/resource.
- Một vài setter của `InvoiceEntity` phát webhook khi `status` đổi.
- Field `amount_minor` chấp nhận string và bị framework tự chuyển sang number.
- Redis cache chứa `InvoiceEntity` và dùng key chỉ gồm `invoice_id`.
- Job import có thể chứa bản ghi của nhiều tenant.
- Khi decoder lỗi, consumer thử deserializer legacy dễ dãi hơn.

### 21.1. Yêu cầu

1. Vẽ sơ đồ **bytes → parser → DTO → policy → domain → DB/event** và chỉ ra các trust boundary.
2. Nêu ít nhất **tám đường vi phạm encapsulation hoặc tăng quyền**.
3. Đề xuất các DTO/action riêng cho **đổi ghi chú**, **duyệt hóa đơn** và **nhập hóa đơn**.
4. Xác định field nào do client được chọn, field nào phải lấy từ nguồn server đáng tin.
5. Thiết kế version/transaction/conditional write để tránh ghi bằng owner hoặc state cũ.
6. Viết sáu test âm tính, hai test lỗi dependency và một test concurrency.
7. Đề xuất chính sách loại bỏ native object deserialization legacy và giới hạn worker IAM.

### 21.2. Gợi ý lời giải

**Lỗi thiết kế:**

- Bind trực tiếp entity có quyền cao.
- Không kiểm tra object-level authorization.
- Caller có thể đổi `tenant_id`, `owner_id`, `amount_minor` hoặc `status`.
- Setter gây webhook trước hoặc ngoài transaction.
- Type coercion mơ hồ đối với số tiền.
- Queue worker tin entity deserialized từ payload là state chuẩn.
- Redis key thiếu tenant và quyền, có thể trộn object.
- Import mixed-tenant không kiểm tra từng item.
- Fallback serializer legacy làm rộng loại object/field được phép.
- Worker có thể ghi với quyền vượt nhiệm vụ.

**Command surface đề xuất:**

| API/command | DTO được nhận | Quyền và invariant |
|---|---|---|
| `changeInvoiceNote` | `note` và `expected_version` | `invoice:update_note` trên đúng invoice/tenant, status cho phép |
| `approveInvoice` | `approval_reference`, `expected_version` | `invoice:approve`, separation of duties khi áp dụng |
| `createInvoiceFromImport` | Các field tạo được allowlist như external ID, line items hợp lệ | `invoice:create` theo tenant đã xác minh |
| `updateImportedInvoice` | Tập field sửa được allowlist và source/version | `invoice:update` đúng item/owner; không đổi tenant qua import |
| `sendInvoiceNotice` | `invoice_id`, recipient scope đã xác minh | Workflow notification riêng, idempotent theo intent |

**Ví dụ test:**

| Tình huống | Kết quả mong đợi |
|---|---|
| Minh sửa note nhưng thêm `status=APPROVED` | Status không thay đổi |
| Minh gửi `tenant_id=Juniper` | Không cập nhật Juniper |
| Minh gửi `amount_minor="999999"` | Không đổi tiền qua note API |
| Input có trường `approved_by` | Không tự đặt người duyệt |
| Queue chứa invoice entity có owner đã bị sửa | Consumer không tin event như quyền ghi |
| Import gồm hai hóa đơn Cedar/Juniper | Không xử lý Juniper ngoài quyền, atomicity đúng |
| Policy service timeout | Không commit và không phát webhook trái phép |
| Legacy decoder không nhận schema mới | Không fallback sang unsafe class reconstruction |
| Hai request note cùng version | Chỉ update theo cơ chế concurrency được định |

**Thiết kế bổ sung:** cache theo scope đáng tin, event DTO riêng mang nguồn/phiên bản, domain methods bảo vệ invariants, worker chỉ có quyền gửi thông báo/đọc đúng dữ liệu và không thể ghi mọi trường `InvoiceEntity`. Với dữ liệu nhạy cảm, phải có kế hoạch migration và test runtime trước khi tắt legacy serializer.

## 22. Review và vận hành: làm sao duy trì boundary lâu dài?

### 22.1. Các điểm kiểm tra trong code review

| Câu hỏi | Dấu hiệu cần chú ý |
|---|---|
| Có nơi nào deserialize trực tiếp HTTP/queue bytes thành ORM entity không? | Controller `@RequestBody Entity`, `Model(**body)`, `setattr` toàn field |
| Có loader khôi phục class tùy ý từ input không? | Native object serialization, dynamic typing, unsafe YAML tags |
| DTO có trường quyền hoặc ownership không cần thiết không? | `is_admin`, `tenant_id`, `owner_id` trong profile patch |
| Có setter/constructor/ORM hook gây side effect khi parse không? | Gửi email, publish event, query hoặc ghi DB |
| Framework có coercion, aliases hoặc unknown field permissive không? | Các loại input khác nhau có thể thành cùng state |
| Có mapping field bị cấm qua import/GraphQL/batch không? | API phụ dùng entity thay vì command DTO |
| Có trust boundary nào chỉ dựa vào dữ liệu đã parse? | Worker tin `approved=true`, DB tin client `tenant_id` |
| Lỗi parser/policy dẫn tới fallback quyền rộng hơn không? | Legacy serializer, admin role, default tenant |
| Resource limit của parser và worker được đo như thế nào? | Không có byte/depth/item/timeout limit |
| Output có serialize raw ORM entity không? | Lộ hash, token, internal flag hoặc metadata ngoài quyền |

### 22.2. Quy trình CI/CD gợi ý

1. Kiểm kê parser/deserializer, định dạng và những entry point hiện có.
2. Định nghĩa DTO/schema, field allowlist và quyền cho mỗi action.
3. Review việc thêm field mới vào entity có làm thay đổi input/output contract ngoài ý muốn không.
4. Chạy unit test schema, type, duplicate/unknown/null; integration test authorization, side effect.
5. Chạy cross-tenant và mixed-batch tests với ID trùng/sai owner.
6. Kiểm thử lỗi parser, policy, worker, database và storage; không cho fail-open.
7. Kiểm tra effective role/IAM, config serializer và runtime dependencies.
8. Đối chiếu legacy version, cache, queue replay và kế hoạch rollback.
9. Ghi bằng chứng: phiên bản build, config, owner, test result và rủi ro tồn dư.

### 22.3. Quan sát và ứng phó sự cố

Các chỉ báo hữu ích:

- Số request bị reject vì unknown field, discriminator/type hoặc cấu trúc bất thường.
- Lần thử thay field `role`, `tenant_id` hoặc `owner_id` qua endpoint không cho phép, nếu có log an toàn.
- Lỗi policy/ownership và cache data mismatch theo tenant.
- Parser resource limit, timeout, worker crash hoặc dead-letter tăng bất thường.
- Event/job sử dụng schema cũ hoặc replay ngoài dự kiến.
- Thay đổi quyền entity/DB role, bật serializer permissive và đường import legacy.

**Không log raw serialized payload** chứa mật khẩu, token, PII hoặc dữ liệu khách hàng không cần thiết. Audit nên gắn **actor–action–resource–kết quả**; khi có nghi vấn mass assignment, khoanh vùng entity/field và side effect bị tác động, bảo vệ bằng chứng, rà soát quyền và xác minh các đường khác cùng chia sẻ model.

## 23. Checklist kiểm soát deserialization vào object trước triển khai

- [ ] Đã xác định nguồn bytes, format, parser và các trust boundary cho HTTP/file/queue/cache/DB.
- [ ] Không nhận native object stream không tin cậy vào cơ chế khôi phục class tùy ý.
- [ ] Không để input tự chọn runtime class hoặc command đặc quyền ngoài allowlist.
- [ ] Parser cấu hình theo kiểu dữ liệu và giới hạn tài nguyên phù hợp; đã test malformed/deep/large input.
- [ ] DTO tách khỏi ORM/domain entity; field allowlist riêng theo action.
- [ ] Unknown field và duplicate keys có xử lý nhất quán theo contract.
- [ ] Type strict với các trường nhạy cảm; tránh coercion mơ hồ và kiểm tra range.
- [ ] Phân biệt absent/null/empty khi semantics update yêu cầu.
- [ ] Client không thể sửa `tenant_id`, `owner_id`, `role`, `is_admin` hoặc field trạng thái bảo vệ qua profile update.
- [ ] Field đặc biệt như role, approval, email verification, MFA có workflow và quyền riêng.
- [ ] Domain object đổi state qua command giữ invariants, không qua setter từ request tùy ý.
- [ ] Constructor, setter, ORM hook và hydration không có side effect nghiệp vụ ẩn ngoài hợp đồng.
- [ ] Object reference/foreign key được kiểm tra ownership, tenant scope và quyền action.
- [ ] Mọi điểm ghi DB có điều kiện resource/tenant/version để giảm TOCTOU.
- [ ] Queue/event được kiểm tra producer, schema version, job state, authority và idempotency.
- [ ] Cache không trở thành nguồn thẩm quyền stale và không trộn dữ liệu tenant.
- [ ] Batch/import áp kiểm tra quyền từng item và contract atomicity/partial success rõ.
- [ ] Khi lỗi parse/validation/authorization không có commit hoặc side effect trái phép.
- [ ] Không fallback sang legacy/unsafe deserializer hoặc role rộng hơn khi gặp lỗi.
- [ ] Không serialize toàn bộ ORM entity ra response nếu có field private/credential.
- [ ] Workload IAM/DB/storage hạn chế tác động nếu decoder/worker bị chiếm.
- [ ] Có unit, integration, negative, concurrency và fault-injection tests có quan sát DB/queue/storage.
- [ ] Có kế hoạch schema/version migration, loại bỏ legacy entry points và kiểm tra rollback.
- [ ] Đã review quyền, rủi ro tồn dư, owner và bằng chứng runtime trước triển khai.

**Kết luận:** **Kiểm soát deserialization vào object** không dừng ở chuyện dùng parser ít lỗ hổng hơn. Encapsulation yêu cầu **dữ liệu đầu vào không được trở thành trạng thái hoặc quyền có thẩm quyền chỉ vì đã được parse hay bind thành object**. Hãy tách bytes, DTO, quyết định authorization, domain command và persistence; giới hạn type/field/resource; tránh native object reconstruction từ nguồn không tin cậy và kiểm tra cả batch, cache, queue, lỗi và concurrency. Khi có bằng chứng rằng mọi đường thay đổi trạng thái đều giữ đúng **least privilege, secure defaults, defense in depth và fail securely**, hệ thống mới giảm được rủi ro mass assignment, privilege escalation và phá vỡ trust boundary trước khi triển khai.
